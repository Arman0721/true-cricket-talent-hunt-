"""Run the pinned YouPI manual-payment modules inside an isolated JS context."""

import hashlib
import json
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

REV = "405327c27d78ae9d0dccdb1e2d2426cefc359477"
FILES = {
    "common/src/enums.js": "b8655dae5f522b272e69bab85f003fe0d2b50826f71158a1adfbe95b663bd6b4",
    "common/src/state-transitions.js": "fb7154f9baef532221daceadce82a6c1b4e8f1a75f1e8f3381c9702591194eb6",
    "common/src/money.js": "794972ae2e97dcb6c56db4dbb186c6352f27ad6cbd994a3dd956e145f64f0f74",
    "common/src/upi.js": "0fff5e69ccc1f30215bfd2255a974e9cdc8a7b75755c29fcfba2886f76427b42",
    "db/src/repositories/payment-session.repository.js": "825b57a0d1ac729cd8bf6ca353a4084d8159c25a3cdb232f79b61f2031c905fa",
}
ACCOUNT = "tcth-sandbox@invalid"


def dependency(name):
    local = Path(__file__).resolve().parent.parent / "YouPI-PG" / "packages" / name
    if local.is_file():
        return local.read_text()
    with urlopen(
        f"https://raw.githubusercontent.com/youpi-pg/YouPI-PG/{REV}/packages/{name}", timeout=6
    ) as res:
        return res.read(120000).decode()


def load_modules(db):
    # Store one verified copy per release in private storage, independent of cold starts.
    row = db.execute("select modules from tcth_youpi_runtime where version=?", (REV,)).fetchone()
    if row:
        sources = row["modules"]
    else:
        with ThreadPoolExecutor(max_workers=5) as pool:
            sources = dict(zip(FILES, pool.map(dependency, FILES)))
    scripts = []
    for name, expected in FILES.items():
        if hashlib.sha256(sources[name].encode()).hexdigest() != expected:
            raise ValueError("Unexpected YouPI dependency")
        scripts.append(re.sub(r"^import .*?$|^export ", "", sources[name], flags=re.MULTILINE))
    if not row:
        db.execute(
            "insert into tcth_youpi_runtime(version,modules) values(?,?::jsonb) on conflict do nothing",
            (REV, json.dumps(sources)),
        )
    return "\n".join(scripts)


# YouPI's repository uses synchronous SQLite. The scratch DB is scoped to one payment
# and one invocation. Only the locked Neon row persists between requests.
SCHEMA = """create table payment_sessions(
    id text primary key, merchant_id, customer_id, receiving_account_id, order_id, attempt_id,
    amount_paise integer, currency, method, status, queue_position, return_url,
    idempotency_key, device_id, verification_level, verification_sources,
    verification_tag, metadata, created_at, updated_at, customer_utr, utr_submitted_at, completed_at)"""

BRIDGE = """
class URLSearchParams {
  constructor(){this.data=new Map()}
  set(k,v){this.data.set(k,v)}
  toString(){return [...this.data].map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&')}
}
const store = {
  execute:(sql,args)=>execute(sql,JSON.stringify(args)),
  queryOne:(sql,args)=>JSON.parse(queryOne(sql,JSON.stringify(args))),
  transaction:fn=>fn()
}
const repo = new PaymentSessionRepository(store);
function run(raw){
  const input=JSON.parse(raw)
  const session=input.reference
    ? repo.submitManualUtr(input.id,input.reference)
    : repo.create({id:input.id,merchantId:input.merchant,orderId:input.id,
        idempotencyKey:input.id,amountPaise:toPaise(input.amount),
        method:PaymentMethod.MANUAL_UPI,status:PaymentStatus.ACTIVE})
  return JSON.stringify({
    status:session.status,paise:String(session.amountPaise),
    uri:buildUpiUri({payeeVpa:input.account,payeeName:input.payee,
        transactionRef:session.orderId,amountPaise:session.amountPaise})
  })
}
"""


def run(db, payment_id, amount, snapshot=None, reference=None, *, merchant=None):
    import quickjs

    account = merchant["upi"] if merchant else ACCOUNT
    payee = merchant["name"] if merchant else "TCTH Test Only"
    identity = "tcth-live" if merchant else "tcth-test"
    if merchant and (
        not account or account.lower().endswith("@invalid") or not payment_id.startswith("TCTHP")
    ):
        raise ValueError("An active receiving account is required")
    modules = load_modules(db)
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(SCHEMA)
        if snapshot:
            columns = [r[1] for r in conn.execute("pragma table_info(payment_sessions)")]
            conn.execute(
                "insert into payment_sessions values (" + ",".join("?" for _ in columns) + ")",
                [snapshot[k] for k in columns],
            )
        js = quickjs.Context()
        js.set_memory_limit(8 * 1024 * 1024)

        # The JS modules have no filesystem, network or PostgreSQL bindings.
        def execute(sql, values):
            conn.execute(sql, json.loads(values))

        def query_one(sql, values):
            return json.dumps(dict(conn.execute(sql, json.loads(values)).fetchone()))

        js.add_callable("execute", execute)
        js.add_callable("queryOne", query_one)
        js.eval(modules + "\n" + BRIDGE)
        result = json.loads(
            js.get("run")(
                json.dumps(
                    {
                        "id": payment_id,
                        "amount": amount,
                        "account": account,
                        "payee": payee,
                        "merchant": identity,
                        "reference": reference,
                    }
                )
            )
        )
        row = dict(conn.execute("select * from payment_sessions where id=?", (payment_id,)).fetchone())
        if (
            row["merchant_id"] != identity
            or row["order_id"] != payment_id
            or row["method"] != "MANUAL_UPI"
            or row["currency"] != "INR"
            or row["amount_paise"] != amount * 100
            or row["customer_utr"] != reference
            or result["status"] != ("MANUAL_REVIEW" if reference else "ACTIVE")
        ):
            raise ValueError("Unexpected YouPI session")
        return result["uri"], row
    finally:
        conn.close()
