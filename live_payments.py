"""Durable player checkouts. Sandbox references are never accepted as confirmation."""

import json
import secrets
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from cms import Invalid, require


def youpi(db, payment_id, amount, merchant, snapshot=None, reference=None):
    from gateway_core import run

    try:
        uri, data = run(db, payment_id, amount, snapshot, reference, merchant=merchant)
        parsed = urlsplit(uri)
        params = parse_qs(parsed.query, keep_blank_values=True)
        if (
            parsed.scheme != "upi"
            or parsed.netloc != "pay"
            or params.get("pa") != [merchant["upi"]]
            or params.get("pn") != [merchant["name"]]
            or params.get("am") != [f"{amount}.00"]
            or params.get("tn") != [payment_id]
            or params.get("cu", ["INR"]) != ["INR"]
        ):
            raise ValueError("Invalid YouPI details")
        params.update(cu=["INR"], tr=[payment_id])
        return "upi://pay?" + urlencode(params, doseq=True, quote_via=quote), data
    except Exception as error:
        print("YouPI checkout unavailable", type(error).__name__, flush=True)
        raise Invalid(
            "YouPI is unavailable. Keep your registration ID and retry later. If paid, do not pay again."
        ) from error


def validate_provider(db, config):
    if config.get("provider") != "youpi" or not config["merchant"]["enabled"]:
        return
    if not db.execute("select to_regclass('tcth_youpi_runtime') as ready").fetchone()["ready"]:
        db.execute("create table if not exists tcth_youpi_runtime(version text primary key, modules jsonb not null)")
        db.execute("alter table tcth_youpi_runtime enable row level security")
    m = config["merchant"]
    require(m.get("upi") and not m["upi"].lower().endswith("@invalid"), "Choose a real receiving UPI ID.")
    # Check both core operations before switching. No live order or funds are created.
    ident = "TCTHP" + secrets.token_hex(10).upper()
    _, row = youpi(db, ident, 199, m)
    youpi(db, ident, 199, m, row, "123456789012")


def open_order(db, row, config):
    m = config["merchant"]
    provider = config.get("provider", "direct")
    require(provider in ("direct","youpi"), "Reopen Payment Status.")
    amount = row["token_fee"] or row["fee"]
    old = db.execute(
        """select * from tcth_live_payments where player=? and provider=? and upi=?
        and amount=? and state='Open'""",
        (row["player"], provider, m["upi"], amount),
    ).fetchone()
    if old and old["payee"] == m["name"]:
        return old
    if old:
        db.execute(
            "update tcth_live_payments set state='Superseded',updated=now() where payment_id=?",
            (old["payment_id"],),
        )
    pid = "TCTHP" + secrets.token_hex(10).upper()
    snapshot = None
    if provider == "youpi":
        uri, snapshot = youpi(db, pid, amount, m)
    else:
        params = {
            "pa": m["upi"],
            "pn": m["name"],
            "am": f"{amount}.00",
            "cu": "INR",
            "tn": "Cricket trial " + str(row["id"]),
        }
        uri = "upi://pay?" + urlencode(params, quote_via=quote)
    return db.execute(
        """insert into tcth_live_payments(payment_id,player,provider,amount,upi,payee,state,uri,snapshot)
          values(?,?,?,?,?,?,'Open',?,?::jsonb) returning *""",
        (pid, row["player"], provider, amount, m["upi"], m["name"], uri, json.dumps(snapshot)),
    ).fetchone()


def claim(db, row, config, payload, utr):
    pid = payload.get("payment_id")
    if pid:
        attempt = db.execute(
            """select * from tcth_live_payments where payment_id=? and player=? and state='Open' for update""",
            (pid, row["player"]),
        ).fetchone()
        require(attempt, "Checkout changed. Refresh and check your status before retrying.")
    else:
        # Old direct UPI tabs have no payment ID. Never silently assign them to YouPI.
        require(
            config.get("provider", "direct") == "direct", "Reopen Payment Status to submit this reference."
        )
        attempt = open_order(db, row, config)
    require(
        attempt["amount"] == (row["token_fee"] or row["fee"]),
        "The fee changed. Contact the organiser before paying again.",
    )
    require(
        not payload.get("recipient") or payload["recipient"] == attempt["upi"],
        "Check the original recipient before resubmitting.",
    )
    snapshot = attempt["snapshot"]
    if attempt["provider"] == "youpi":
        merchant = {"upi": attempt["upi"], "name": attempt["payee"]}
        _, snapshot = youpi(db, attempt["payment_id"], attempt["amount"], merchant, snapshot, utr)
    db.execute(
        """update tcth_live_payments set state='Under review',utr=?,updated=now(),snapshot=?::jsonb
        where payment_id=?""",
        (utr, json.dumps(snapshot), attempt["payment_id"]),
    )
    db.execute(
        """update tcth_live_payments set state='Superseded',updated=now()
        where player=? and state='Open'""",
        (row["player"],),
    )
    return attempt


def decision(db, row, state):
    db.execute(
        """update tcth_live_payments set state=?, updated=now()
       where player=? and state='Under review' and utr=?""",
        (state, row["player"], row["utr"]),
    )


def dashboard_rows(db):
    # Only the latest matching receipt is public to authenticated staff; no runtime snapshots.
    return db.execute("""select r.*,r.xmin::text as revision, coalesce(a.id,p.payment_id) as payment_id,
      case when a.id is not null then 'phonepe' else p.provider end as provider
      from registrations r left join lateral (
       select payment_id,provider from tcth_live_payments
       where player=r.player and utr=r.utr and state=r.payment order by updated desc limit 1
      ) p on true left join tcth_phonepe_orders a on a.player=r.player and a.transaction_id=r.receipt
        and r.payment_method='PhonePe' order by r.id desc""")


def staff_view(db, config):
    """Only current, actionable transactions and original receipts, without personal contact fields."""
    rows = list(
        db.execute(
            """select * from (select p.payment_id as id,p.provider,p.amount,p.utr as reference,
          p.upi,p.created,p.updated,r.id as reg_id,r.player,r.name,r.role,r.payment_plan as plan,
          r.xmin::text as revision,
          case p.state when 'Verified' then 'Approved' when 'Rejected' then 'Declined'
              when 'Open' then 'Active' else p.state end as state
        from tcth_live_payments p join registrations r on r.player=p.player
        where not r.archived and p.state<>'Superseded'
          and (p.state<>'Open' or (r.payment in ('Unpaid','Rejected') and r.status<>'Cancelled'
             and p.provider=? and p.upi=? and p.amount=coalesce(nullif(r.token_fee,0),r.fee)))
        union all
        select a.id,'phonepe',a.amount,a.transaction_id,coalesce(a.method,'PhonePe PG'),
               a.created,a.updated,r.id,r.player,r.name,r.role,r.payment_plan,r.xmin::text,a.state
          from tcth_phonepe_orders a join registrations r on a.player=r.player
        ) ledger order by (state in ('Under review','Mismatch')) desc,updated desc limit 500""",
            (config.get("provider", "direct"), config["merchant"].get("upi", "")),
        )
    )
    return {
        "rows": rows,
        "enabled": config["merchant"]["enabled"],
        "provider": config.get("provider", "direct"),
        "upi": config["merchant"].get("upi", ""),
    }
