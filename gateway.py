"""Admin-only synthetic payments. Never writes to the real player or merchant tables."""

import base64
import io
import json
import re
import secrets
from urllib.parse import parse_qs, urlsplit

import segno

import gateway_core as core
from cms import require

SCHEMA = """
create table if not exists tcth_youpi_runtime(version text primary key, modules jsonb not null);
create table if not exists tcth_youpi_controls(id int primary key check(id=1), paused boolean not null default false);
insert into tcth_youpi_controls(id) values(1) on conflict do nothing;
create table if not exists tcth_youpi_tests(
    id text primary key, request_key text unique not null, role text not null, plan text not null,
    amount int not null, ground int not null, reference text unique not null,
    state text not null check (state in ('Active','Under review','Approved','Declined','Expired')),
    created timestamptz not null default now(), updated timestamptz not null default now(),
    snapshot jsonb not null, uri text not null);
alter table tcth_youpi_runtime enable row level security;
alter table tcth_youpi_controls enable row level security;
alter table tcth_youpi_tests enable row level security;
"""


def ensure(db):
    if not db.execute("select to_regclass('tcth_youpi_tests') as ready").fetchone()["ready"]:
        db.execute("select pg_advisory_xact_lock(736901129)")
        db.conn.execute(SCHEMA)


def invoke(db, *args):
    try:
        return core.run(db, *args)
    except Exception as error:
        print("YouPI test unavailable", type(error).__name__, flush=True)
        raise RuntimeError("Gateway pending") from error


def qr(uri):
    out = io.BytesIO()
    segno.make_qr(uri, error="m").save(out, kind="png", scale=5)
    return base64.b64encode(out.getvalue()).decode()


def handle(site, db, config, post, body):
    ensure(db)
    if post:
        db.execute("set local lock_timeout='8s'")
    paused = db.execute(
        "select paused from tcth_youpi_controls where id=1" + (" for update" if post else "")
    ).fetchone()["paused"]
    fees = {k: v for k, v in config["fees"].items() if v > 0}
    from payments import TOKEN

    if not post:
        rows = list(
            db.execute("""select id,role,plan,amount,ground,reference,created,updated,
            case when state='Active' and created<=now()-interval '5 minutes' then 'Expired' else state end as state
            from tcth_youpi_tests order by created desc limit 100""")
        )
        selected = parse_qs(urlsplit(site.path).query).get("payment", [""])[0]
        current = None
        if selected:
            current = db.execute(
                """select id,role,amount,ground,plan,reference,uri,
                case when state='Active' and created<=now()-interval '5 minutes' then 'Expired' else state end as state
                from tcth_youpi_tests where id=?""",
                (selected,),
            ).fetchone()
            if current:
                uri = current.pop("uri")
                if current["state"] == "Active":
                    current["qr"] = qr(uri)
        ready = bool(db.execute("select 1 from tcth_youpi_runtime where version=?", (core.REV,)).fetchone())
        return site.reply(
            {
                "rows": rows,
                "current": current,
                "paused": paused,
                "fees": fees,
                "token": TOKEN,
                "ready": ready,
                "revision": core.REV[:7],
            }
        )
    action = body.get("action")
    try:
        if action == "pause":
            require(type(body.get("paused")) == bool, "Select pause or resume.")
            db.execute("update tcth_youpi_controls set paused=? where id=1", (body["paused"],))
            result = {"paused": body["paused"]}
        elif action == "start":
            require(not paused, "Sandbox paused. Resume it in Gateway admin.")
            role, plan, key = body["role"], body["plan"], body["key"]
            require(
                role in fees and plan in ("full", "partial") and re.fullmatch("[a-f0-9]{32}", key),
                "Check the checkout details.",
            )
            amount = TOKEN if plan == "partial" else fees[role]
            ground = fees[role] if plan == "partial" else 0
            require(
                amount == body["amount"] and ground == body["ground"], "Fees changed. Refresh the checkout."
            )
            row = db.execute(
                "select *,created>now()-interval '5 minutes' as fresh from tcth_youpi_tests where request_key=?",
                (key,),
            ).fetchone()
            if row:
                require(
                    row["state"] == "Active"
                    and row["fresh"]
                    and (row["role"], row["plan"], row["amount"], row["ground"])
                    == (role, plan, amount, ground),
                    "This test has ended or changed. Start a new test.",
                )
            else:
                require(
                    db.execute(
                        "select count(*) as n from tcth_youpi_tests where created>now()-interval '24 hours'"
                    ).fetchone()["n"]
                    < 20,
                    "20 test checkouts started in the last 24 hours. Try later.",
                )
                pid = "YP-" + secrets.token_hex(8).upper()
                ref = str(100000000000 + secrets.randbelow(900000000000))
                uri, snapshot = invoke(db, pid, amount)
                params = parse_qs(urlsplit(uri).query, keep_blank_values=True)
                require(
                    uri.startswith("upi://pay?")
                    and params.get("pa") == [core.ACCOUNT]
                    and params.get("am") == [f"{amount}.00"]
                    and params.get("tn") == [pid],
                    "Invalid test checkout.",
                )
                row = db.execute(
                    """insert into tcth_youpi_tests(id,request_key,role,plan,amount,ground,reference,state,snapshot,uri)
                    values(?,?,?,?,?,?,?,'Active',?::jsonb,?) returning *""",
                    (pid, key, role, plan, amount, ground, ref, json.dumps(snapshot), uri),
                ).fetchone()
            result = {
                "id": row["id"],
                "reference": row["reference"],
                "qr": qr(row["uri"]),
                "amount": amount,
                "ground": ground,
                "expires": int(row["created"].timestamp() + 300),
            }
        elif action in ("submit", "approve", "decline"):
            row = db.execute(
                "select *,created>now()-interval '5 minutes' as fresh from tcth_youpi_tests where id=? for update",
                (body["id"],),
            ).fetchone()
            require(row and row["reference"] == body["reference"], "Test reference does not match.")
            state = {"submit": "Under review", "approve": "Approved", "decline": "Declined"}[action]
            if row["state"] == state:
                result = {"state": state}
            else:
                snapshot = row["snapshot"]
                if action == "submit":
                    require(
                        not paused and row["fresh"] and row["state"] == "Active",
                        "Test paused or expired. Start a new test.",
                    )
                    _, snapshot = invoke(db, row["id"], row["amount"], snapshot, row["reference"])
                else:
                    require(
                        row["state"] == "Under review" and snapshot["status"] == "MANUAL_REVIEW",
                        "Only pending references can be reviewed.",
                    )
                db.execute(
                    "update tcth_youpi_tests set state=?,updated=now(),snapshot=?::jsonb where id=?",
                    (state, json.dumps(snapshot), row["id"]),
                )
                result = {"state": state}
        else:
            return site.reply({"error": "Unknown action."}, 400)
        db.commit()
        return site.reply(result)
    except RuntimeError:
        db.conn.rollback()
        return site.reply({"error": "YouPI test unavailable. The live UPI account is unchanged."}, 503)
