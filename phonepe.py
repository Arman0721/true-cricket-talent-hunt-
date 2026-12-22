"""PhonePe Standard Checkout v2, direct merchant. Only the status API can confirm an order."""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlencode, urlsplit

from cms import require

ORIGIN = "https://true-cricket-talent-hunt-hg7f.vercel.app"
WEBHOOK = "/api/phonepe/webhook"
FIELDS = ("CLIENT_ID", "CLIENT_SECRET", "CLIENT_VERSION", "MERCHANT_ID", "WEBHOOK_USERNAME", "WEBHOOK_PASSWORD")
AUTH = "/apis/identity-manager/v1/oauth/token"
BASE = "/apis/pg/checkout/v2"
lock = threading.Lock()
cached = None
UNAVAILABLE = "PhonePe could not confirm this request. Check Payment Status before retrying. Do not pay twice."


class Unavailable(Exception):
    pass


def env(key):
    return os.environ.get("PHONEPE_" + key, "").strip()


def setup():
    missing = ["PHONEPE_" + key for key in FIELDS if not env(key)]
    production = not os.environ.get("VERCEL") or os.getenv("VERCEL_ENV") == "production"
    return dict(missing=missing, webhook=ORIGIN + WEBHOOK, production=production,
                ready=production and not missing and env("CLIENT_VERSION").isdigit(),
                merchant="…" + env("MERCHANT_ID")[-4:] if env("MERCHANT_ID") else "")


def identity():
    return hashlib.sha256((env("MERCHANT_ID") + ":" + env("CLIENT_ID")).encode()).hexdigest()


def connected(config):
    return setup()["ready"] and config.get("phonepe_identity") == identity()


def authorized(headers):
    if not setup()["ready"]:
        return False
    expected = hashlib.sha256((env("WEBHOOK_USERNAME") + ":" + env("WEBHOOK_PASSWORD")).encode()).hexdigest()
    return hmac.compare_digest(expected.encode(), headers.get("Authorization", "").strip().lower().encode())


def exchange(path, body=None, token=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if path == AUTH:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(body).encode()
    else:
        headers["Authorization"] = "O-Bearer " + token
        if body is not None:
            body = json.dumps(body).encode()
    # No configurable destination or HTTP redirects for merchant credentials.
    conn = HTTPSConnection("api.phonepe.com", timeout=4)
    try:
        conn.request("POST" if body else "GET", path, body, headers)
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            raise Unavailable(UNAVAILABLE)
        obj = json.loads(response.read(150000))
        require(isinstance(obj, dict), UNAVAILABLE)
        return obj
    except (OSError, HTTPException, ValueError) as exc:
        raise Unavailable(UNAVAILABLE) from exc
    finally:
        conn.close()


def token(refresh=False):
    global cached
    require(setup()["ready"], "Complete PhonePe production settings in Vercel before enabling payments.")
    with lock:
        if not refresh and cached and cached[0] == identity() and cached[1] > time.time() + 60:
            return cached[2]
        auth = exchange(AUTH, dict(client_id=env("CLIENT_ID"), client_version=env("CLIENT_VERSION"),
                                   client_secret=env("CLIENT_SECRET"), grant_type="client_credentials"))
        require(auth.get("access_token") and auth.get("token_type") == "O-Bearer"
                and int(auth.get("expires_at", 0)) > time.time(), UNAVAILABLE)
        cached = identity(), int(auth["expires_at"]), auth["access_token"]
        return cached[2]


def activate(config):
    token(refresh=True)
    config["phonepe_identity"] = identity()


def pending(db, player):
    return db.execute("""select *,expire_at>now() as valid from tcth_phonepe_orders
                         where player=? and state in ('Pending','Mismatch')""", (player,)).fetchone()


def profile(db, player, config, result):
    order = pending(db, player)
    enabled = config.get("provider") == "phonepe" and config["merchant"]["enabled"]
    if not order and not enabled:
        return False
    result.update(provider="phonepe", can_submit=False, can_start=enabled and connected(config),
                  pending=bool(order), conflict=False)
    if not order:
        result["failed"] = bool(db.execute(
            "select 1 from tcth_phonepe_orders where player=? and state='Failed' limit 1", (player,)
        ).fetchone())
    if order:
        conflict = order["state"] == "Mismatch" or order["amount"] != result["online"]
        result.update(payment_id=order["id"], expires_at=order["expire_at"].timestamp(), conflict=conflict,
                      can_start=result["can_start"] and order["valid"] and not conflict
                      and order["merchant"] == identity())
    return True


def start(db, row, config, amount):
    require(config.get("provider") == "phonepe" and config["merchant"]["enabled"] and connected(config),
            "PhonePe is unavailable. Refresh Payment Status.")
    require(row["status"] != "Cancelled" and row["payment"] in ("Unpaid", "Rejected")
            and amount == (row["token_fee"] or row["fee"]) and amount > 0, "Refresh Payment Status.")
    order = pending(db, row["player"])
    if order:
        require(order["state"] == "Pending" and order["amount"] == amount and order["valid"]
                and order["merchant"] == identity(), "Check your existing payment before retrying.")
        return dict(id=order["id"], url=order["url"])
    limit = db.execute("""select count(*) as n from tcth_phonepe_orders
                        where player=? and created>now()-interval '1 hour'""", (row["player"],)).fetchone()
    require(limit["n"] < 10, "Too many attempts. Please try again later.")
    pid = "TCTHPP" + secrets.token_hex(12).upper()
    body = dict(merchantOrderId=pid, amount=amount * 100, expireAfter=300,
                paymentFlow=dict(type="PG_CHECKOUT", merchantUrls=dict(redirectUrl=ORIGIN + "/status/#payment")))
    reply = exchange(BASE + "/pay", body, token())
    url = urlsplit(reply.get("redirectUrl", ""))
    require(reply.get("state") == "PENDING" and url.scheme == "https" and
            re.fullmatch(r"[a-zA-Z0-9.-]+\.phonepe\.com", url.netloc)
            and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", reply.get("orderId", ""))
            and int(reply.get("expireAt", 0)) > time.time()*1000, UNAVAILABLE)
    db.execute("""insert into tcth_phonepe_orders(id,player,amount,merchant,provider_id,url,expire_at)
               values(?,?,?,?,?,?,to_timestamp(? / 1000.0))""",
               (pid, row["player"], amount, identity(), reply["orderId"], reply["redirectUrl"], reply["expireAt"]))
    return dict(id=pid, url=reply["redirectUrl"])


def reconcile(db, pid, event=None):
    order = db.execute("select * from tcth_phonepe_orders where id=?", (pid,)).fetchone()
    if not order:
        return "Unknown"
    if event:
        require(event.get("merchantId") == env("MERCHANT_ID") and event.get("orderId") == order["provider_id"]
                and event.get("amount") == order["amount"]*100, "Order mismatch.")
    if order["state"] != "Pending":
        return order["state"]
    require(order["merchant"] == identity(), "Check the merchant account for this order.")
    if not event:
        # Claim one check per interval across Vercel instances. Webhooks bypass the polling delay.
        due = db.execute("""update tcth_phonepe_orders set checked=now() where id=? and state='Pending'
                           and (checked is null or checked<now()-interval '10 seconds') returning id""", (pid,)).fetchone()
        db.commit()
        if not due:
            return "Pending"
    reply = exchange(BASE + "/order/" + pid + "/status?details=true", token=token())
    amount = order["amount"] * 100
    require(reply.get("orderId") == order["provider_id"] and reply.get("amount") == amount
            and reply.get("merchantOrderId", pid) == pid and reply.get("merchantId", env("MERCHANT_ID")) == env("MERCHANT_ID")
            and reply.get("currency", "INR") == "INR", "Order mismatch.")
    state = reply.get("state")
    if state == "PENDING":
        if event:
            raise Unavailable(UNAVAILABLE)  # Request redelivery after the provider has converged.
        return "Pending"
    successes = [p for p in reply.get("paymentDetails") or [] if p.get("state") == "COMPLETED"]
    require(state in ("FAILED", "COMPLETED"), UNAVAILABLE)
    transaction = method = None
    if state == "COMPLETED":
        require(len(successes) == 1 and successes[0].get("amount") == amount, "Payment mismatch.")
        transaction = successes[0].get("transactionId", "")
        require(re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", transaction), "Missing payment reference.")
        method = str(successes[0].get("paymentMode", "PhonePe"))[:40]
    else:
        require(not successes, "Payment mismatch.")

    # Lock in the same order as admin edits. No network calls inside this critical section.
    row = db.execute("select * from registrations where player=? for update", (order["player"],)).fetchone()
    current = db.execute("select state from tcth_phonepe_orders where id=? for update", (pid,)).fetchone()
    if current["state"] != "Pending":
        return current["state"]
    outcome = "Failed"
    if transaction:
        outcome = "Mismatch"
        if (not row["archived"] and row["status"] != "Cancelled" and row["payment"] in ("Unpaid","Rejected")
                and (row["token_fee"] or row["fee"]) == order["amount"]):
            outcome = "Approved"
            db.execute("""update registrations set payment='Verified',status='Confirmed',verified=clock_timestamp() at time zone 'UTC',
                payment_method='PhonePe',receipt=?,utr=null,payee='',note='' where player=?""",
                (transaction, row["player"]))
            db.execute("""update tcth_live_payments set state='Superseded',updated=now()
                       where player=? and state='Open'""", (row["player"],))
    db.execute("""update tcth_phonepe_orders set state=?,updated=now(),checked=now(),
                  transaction_id=?,method=?,url=null where id=?""", (outcome, transaction, method, pid))
    db.execute("insert into history(action,player,details) values(?,?,?)",
               ("PhonePe " + outcome, row["player"], f"{pid} · ₹{order['amount']} · {transaction or ''}"))
    return outcome


def webhook(db, data):
    if data.get("event") not in ("checkout.order.completed", "checkout.order.failed"):
        return "Ignored"
    event = data["payload"]
    return reconcile(db, event["merchantOrderId"], event)
