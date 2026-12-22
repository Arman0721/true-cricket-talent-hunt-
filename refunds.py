"""Refund requests and manual payout receipts. This module never transfers funds."""
import re
from cms import require, text


def summary(db, player):
    entries = list(db.execute("""select id, amount, state, updated from tcth_refunds
        where player=? order by id desc""", (player,)))
    return dict(refunds=entries,
                refunded=sum(r["amount"] for r in entries if r["state"]=="Returned"),
                reserved=sum(r["amount"] for r in entries if r["state"] in ("Requested","Approved")))


def active(db, player):
    return db.execute("select 1 from tcth_refunds where player=? and state<>'Declined' limit 1",
                      (player,)).fetchone()


def create(db, row, payload, source):
    # Registration is locked by the caller, including for staff-created requests.
    require(row["payment"]=="Verified" and not row["archived"], "Choose a confirmed payment.")
    received=(row["token_fee"] or row["fee"])+(row["fee"] if row["ground_paid_at"] else 0)
    state=summary(db,row["player"])
    require(not state["reserved"], "A refund is already in progress.")
    amount=payload["amount"]
    require(type(amount) is int and 0 < amount <= received-state["refunded"],
            "Enter a whole rupee amount within the refundable balance.")
    reason=text(payload["reason"],350,True)
    request=db.execute("""insert into tcth_refunds(player,amount,reason,source)
                       values(?,?,?,?) returning id""",(row["player"],amount,reason,source)).fetchone()
    db.execute("insert into history(action,player,details) values(?,?,?)",
               ("Refund requested",row["player"],f"#{request['id']} · ₹{amount} · {source}"))


def manage(db, payload):
    if payload["action"]=="request":
        row=db.execute("select * from registrations where player=? for update",
                       (payload["player"].strip().upper(),)).fetchone()
        require(row,"Check the registration ID.")
        return create(db,row,payload,"Admin")
    item=db.execute("select * from tcth_refunds where id=? for update",(payload["id"],)).fetchone()
    target=payload["action"]
    require(item and item["state"]==payload["state"] and target in
            {"Requested":("Approved","Declined"),"Approved":("Returned","Declined")}.get(item["state"],()),
            "Refund changed. Refresh and check its status.")
    reference=None
    method=None
    if target=="Returned":
        method=payload["method"]
        reference=payload["reference"].strip().upper()
        require(method in ("Bank transfer","UPI","PhonePe","Cash","Card") and
                re.fullmatch(r"[A-Z0-9][A-Z0-9_./-]{3,79}",reference),
                "Enter a payment reference or a numbered cash receipt.")
        require(method!="UPI" or re.fullmatch(r"[0-9]{12}",reference),"Enter a 12-digit UPI refund reference.")
        require(not db.execute("""select 1 from registrations where player=? and
                    (upper(utr)=? or upper(receipt)=? or upper(ground_ref)=?)""",
                    (item["player"],reference,reference,reference)).fetchone(),
                "Use the outgoing refund reference, not the original payment receipt.")
    db.execute("""update tcth_refunds set state=?, updated=now(),method=?, reference=?,
                 approved_at=case when ?='Approved' then now() else approved_at end where id=?""",
               (target,method,reference,target,item["id"]))
    db.execute("insert into history(action,player,details) values(?,?,?)",
               ("Refund "+target.lower(),item["player"],f"#{item['id']} · ₹{item['amount']} · {reference or ''}"))


def staff(db):
    return list(db.execute("""select f.*,r.name,r.trials from tcth_refunds f join registrations r using(player)
               order by (f.state in ('Requested','Approved')) desc,f.updated desc limit 500"""))
