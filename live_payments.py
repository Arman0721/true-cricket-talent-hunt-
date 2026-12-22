"""Durable player checkouts. Sandbox references are never accepted as confirmation."""

import json
import re
import io
import time
import cms
import secrets
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from cms import Invalid, require, text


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


def save_bank(config, payload):
    if payload.get("remove") is True:
        config.pop("bank", None)
        return
    number=payload["number"].strip()
    ifsc=payload["ifsc"].strip().upper()
    require(re.fullmatch(r"[0-9]{6,20}",number) and number==payload["confirm"].strip(),
            "Enter the same account number twice, including leading zeros.")
    require(re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}",ifsc), "Enter a valid 11-character IFSC.")
    require(type(payload["enabled"]) is bool,"Choose whether to accept transfers.")
    config["bank"]=dict(name=text(payload["name"],80,True),bank=text(payload["bank"],80,True),
                        number=number,ifsc=ifsc,enabled=payload["enabled"])


def bank_enabled(config):
    return bool(config.get("bank",{}).get("enabled") and config["merchant"]["enabled"]
                and config.get("provider","direct") in ("direct","youpi"))


def bank_label(bank):
    return bank["bank"]+" · ••••"+bank["number"][-4:]+" · "+bank["ifsc"]


WINDOW = 300


def save_proof(db, payment_id, encoded):
    # Private receipts must never go through the publicly served CMS media store.
    image = cms.upload(encoded)
    image.thumbnail((1600,1600))
    output = io.BytesIO()
    image.save(output,format="WEBP",quality=88)
    require(db.execute('''insert into tcth_payment_proofs(payment_id,image) values(?,?)
                          on conflict do nothing returning payment_id''',
                       (payment_id,output.getvalue())).fetchone(), "A screenshot is already attached.")


def open_order(db, row, config, bank=None, renew=None):
    m = config["merchant"]
    provider = config.get("provider", "direct")
    require(provider in ("direct","youpi"), "Reopen Payment Status.")
    if bank:
        require(bank_enabled(config),"Bank transfers are unavailable.")
        provider="bank"
        m=dict(upi=bank_label(bank),name=bank["name"])
    amount = row["token_fee"] or row["fee"]
    old = db.execute(
        """select * from tcth_live_payments where player=? and provider=? and upi=?
        and amount=? and state='Open'""",
        (row["player"], provider, m["upi"], amount),
    ).fetchone()
    if renew:
        require(not bank and old and old["payment_id"] == renew and old["payee"] == m["name"]
                and old["created"].timestamp() + WINDOW <= time.time(),
                "Refresh the checkout and check your payment status.")
    if not renew and old and old["payee"] == m["name"]:
        return old
    if old:
        db.execute(
            "update tcth_live_payments set state='Superseded',updated=now() where payment_id=?",
            (old["payment_id"],),
        )
    pid = "TCTHP" + secrets.token_hex(10).upper()
    snapshot = None
    if provider == "bank":
        uri = ""
    elif provider == "youpi":
        uri, snapshot = youpi(db, pid, amount, m)
    else:
        params = {
            "pa": m["upi"],
            "pn": m["name"],
            "am": f"{amount}.00",
            "cu": "INR",
            "tn": "Cricket trial " + str(row["id"]),
            "tr": pid,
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
    if attempt["provider"]=="bank":
        require(re.fullmatch(r"[A-Z0-9]{8,30}",utr) and any(v.isdigit() for v in utr),
                "Check the IMPS or NEFT reference on your bank receipt.")
    else:
        require(re.fullmatch(r"[0-9]{12}",utr),"Enter the 12-digit UPI reference.")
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
    return db.execute("""select r.*,r.xmin::text as revision, exists(select 1 from tcth_payment_proofs x where x.payment_id=p.payment_id) as has_proof,
      coalesce(a.id,p.payment_id) as payment_id,
      case when a.id is not null then 'phonepe' else p.provider end as provider
      from registrations r left join lateral (
       select payment_id,provider from tcth_live_payments
       where player=r.player and utr=r.utr and state=r.payment order by updated desc limit 1
      ) p on true left join tcth_phonepe_orders a on a.player=r.player and a.transaction_id=r.receipt
        and r.payment_method='PhonePe'
where r.status is distinct from 'Deleted' order by r.id desc""")


def staff_view(db, config):
    """Only current, actionable transactions and original receipts, without personal contact fields."""
    rows = list(
        db.execute(
            """select ledger.*,exists(select 1 from tcth_payment_proofs x where x.payment_id=ledger.id) as has_proof
        from (select p.payment_id as id,p.provider,p.amount,p.utr as reference,
          p.upi,p.created,p.updated,r.id as reg_id,r.player,r.name,r.role,r.payment_plan as plan,
          r.xmin::text as revision,
          case p.state when 'Verified' then case when r.utr=p.utr and r.payment='Verified' then 'Approved'
              else 'Adjusted' end when 'Rejected' then 'Declined'
              when 'Open' then case when p.provider<>'bank' and p.created+interval '5 minutes'<=now()
                   then 'Expired' else 'Active' end else p.state end as state
        from tcth_live_payments p join registrations r on r.player=p.player
        where not r.archived and p.state<>'Superseded'
          and (p.state<>'Open' or (r.payment in ('Unpaid','Rejected') and r.status<>'Cancelled'
             and ((p.provider=? and p.upi=?) or (p.provider='bank' and p.upi=?)) and p.amount=coalesce(nullif(r.token_fee,0),r.fee)))
        union all
        select a.id,'phonepe',a.amount,a.transaction_id,coalesce(a.method,'PhonePe PG'),
               a.created,a.updated,r.id,r.player,r.name,r.role,r.payment_plan,r.xmin::text,a.state
          from tcth_phonepe_orders a join registrations r on a.player=r.player
        union all
        select 'STAFF-'||r.id,'manual',coalesce(nullif(r.token_fee,0),r.fee),
               coalesce(r.utr,r.receipt),r.payment_method,r.created at time zone 'UTC',
               coalesce(r.verified,r.created) at time zone 'UTC',r.id,r.player,r.name,r.role,
               r.payment_plan,r.xmin::text,'Approved'
          from registrations r where not r.archived and r.payment='Verified' and r.fee+r.token_fee>0
          and r.payment_method<>'PhonePe' and not exists
          (select 1 from tcth_live_payments p where p.player=r.player and p.utr=r.utr and p.state='Verified')
        union all
        select 'GROUND-'||r.id,'ground',r.fee,r.ground_ref,r.ground_method,
               r.ground_paid_at at time zone 'UTC',r.ground_paid_at at time zone 'UTC',r.id,r.player,
               r.name,r.role,'ground',r.xmin::text,'Approved'
          from registrations r where not r.archived and r.ground_paid_at is not null
        ) ledger order by (state in ('Under review','Mismatch')) desc,updated desc limit 500""",
            (config.get("provider", "direct"), config["merchant"].get("upi", ""),
             bank_label(config["bank"]) if bank_enabled(config) else ""),
        )
    )
    totals=db.execute("""select coalesce(sum(coalesce(nullif(token_fee,0),fee)
          +case when ground_paid_at is null then 0 else fee end),0) as collected
          from registrations where payment='Verified'""").fetchone()
    return {
        "rows": rows, "totals":totals,"bank":bank_enabled(config),
        "enabled": config["merchant"]["enabled"],
        "provider": config.get("provider", "direct"),
        "upi": config["merchant"].get("upi", ""),
    }
