"""Regression tests for the real HTTP handlers on a disposable local database."""
import base64
import gzip
import io
import json
import secrets
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request
from smoke_test import run


def exercise(base, password):
    import database
    import segno
    import zxingcpp
    from PIL import Image

    assert not database.dsn and database.folder.parent.name.startswith(".pgtest-")
    admin = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def call(path, data=None, status=200, client=admin):
        request = Request(base + path, None if data is None else json.dumps(data).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            result = client.open(request, timeout=25)
        except HTTPError as error:
            result = error
        with result:
            payload = result.read()
            assert result.status == status, (path, result.status, payload[:140])
            return json.loads(payload) if result.headers.get_content_type() == "application/json" else payload

    def config():
        return call("/api/dashboard")["config"]

    call("/api/dashboard", status=401)
    call("/api/login", dict(user="admin123", password=password))
    original = config()
    assert not call("/options")["checkout"]
    form = dict(name="Test Player", phone="9000000000", state="Rajasthan", email="",
                trials=["Jaipur"], role=next(iter(original["fees"])), request_key=secrets.token_hex(16))
    form["fee"] = original["fees"][form["role"]]

    def register(_):
        return call("/register", form, client=build_opener(ProxyHandler({})))["player"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(register, range(4)))
    assert len(set(ids)) == 1 and len(call("/api/dashboard")["players"]) == 1
    call("/register", dict(form, name="Changed"), 409)
    credentials = dict(player=ids[0], phone=form["phone"])
    assert not call("/profile", credentials)["can_submit"]
    call("/payment", dict(credentials, utr="111111111111"), 409)

    def image(upi):
        output = io.BytesIO()
        segno.make_qr(f"upi://pay?pa={upi}&cu=INR").save(output, kind="png", scale=6)
        return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()

    accounts = [dict(name="First", vendor="One", upi="first@invalid"),
                dict(name="Second", vendor="Two", upi="second@invalid")]
    merchant = dict(version=original["version"], password=password, enabled=True, active=0, accounts=accounts)
    accounts[0]["qr"] = image(accounts[1]["upi"])
    call("/api/merchant", merchant, 400)
    accounts[0]["qr"] = image(accounts[0]["upi"])
    call("/api/merchant", merchant)
    assert call("/profile", credentials)["upi"] == accounts[0]["upi"]
    current = config()
    call("/api/merchant", dict(merchant, active=1, version=current["version"], accounts=current["accounts"]))
    assert call("/options")["checkout"]
    proof = dict(credentials, utr="111111111111", recipient=accounts[0]["upi"])
    call("/payment", proof, 409)
    proof.update(recipient=accounts[1]["upi"])
    call("/payment", dict(proof, amount=1), 409)
    amounts = set()
    for role, fee in original["fees"].items():
        for plan in ("full", "partial"):
            player = call("/register", dict(form, role=role, fee=fee, payment_plan=plan,
                                            request_key=secrets.token_hex(16)))["player"]
            profile = call("/profile", dict(credentials, player=player))
            png = Image.open(io.BytesIO(base64.b64decode(profile["qr"])))
            decoded = zxingcpp.read_barcode(png).text
            assert decoded == profile["uri"]
            fields = parse_qs(urlsplit(decoded).query)
            amount = 199 if plan == "partial" else fee
            amounts.add(amount)
            assert fields["am"] == [f"{amount}.00"] and fields["cu"] == ["INR"]
            assert fields["pa"] == [proof["recipient"]]
            assert "phone" not in profile and "utr" not in profile
    assert amounts == {199, 999, 1199}
    assert call("/payment", proof)["payment"] == "Under review"
    call("/payment", dict(proof, player=player), 409)
    print("Concurrent retries, recipient changes, QR decoding, fees and duplicate UTR checks passed.")

    pic = image("test@invalid")
    page = "/pages/qa-page/"
    section = dict(alt="Picture", title="Test section", body="Added text", position="after", image=pic)
    change = dict(version=config()["version"], extra={"qa-page": dict(title="QA page", body="Page body")},
                  layouts={page: dict(sections=[section])}, questions=[["Test question?", "Test answer."]],
                  slides=[dict(original["slides"][0], pic=pic)],
                  info=dict(original["info"], description="A test description"))
    call("/api/config", change)
    call("/api/config", change, 409)
    assert b"Added text" in call(page) and b"Test answer." in call("/faq/")
    assert b"A test description" in call("/")
    current = config()
    for name in current["library"]:
        assert Image.open(io.BytesIO(call("/" + name))).format == "WEBP"
    call("/api/config", dict(version=current["version"], extra={}, layouts={}, slides=original["slides"]))
    call(page, status=404)
    gallery = dict(version=config()["version"], name="new-gallery")
    call("/api/image", dict(gallery, data="invalid"), 400)
    call("/api/image", dict(gallery, data=pic.split(",")[1]))
    current = config()
    name = current["gallery"][-1]
    assert Image.open(io.BytesIO(call("/" + name))).format == "WEBP"
    call("/api/remove-photo", dict(version=current["version"], name=name))
    call("/" + name, status=404)
    print("Site settings, FAQ, slides, page editor, stale writes and gallery checks passed.")

    with database.connect() as db:
        db.execute("""insert into registrations(player,name,phone,state,trials,role,fee)
            select 'QA-'||i, 'Example', '9000000000', 'Rajasthan', 'Jaipur', 'Bowler', 999
            from generate_series(1,5000) i""")

    def roster():
        with database.connect() as db:
            return db.execute("select player,xmin::text as revision from registrations where left(player,3)='QA-'").fetchall()

    batch = dict(rows=[dict(row, score=90, manual="A") for row in roster()],
                 version=call("/api/revision")["version"], publish=True)
    batch["rows"][-1]["score"] = 101
    call("/api/results", batch, 400)
    batch["rows"][-1]["score"] = 90
    call("/api/results", batch)
    call("/api/results", batch, 400)
    call("/api/attendance", dict(city="Jaipur", rows=[dict(row, state="Present") for row in roster()]))
    with database.connect() as db:
        assert db.execute("""select count(*) as n from registrations where
            attendance->>'Jaipur'='Present' and trial_result->>'grade'='A'""").fetchone()["n"] == 5000
        assert db.execute("select count(*) as n from history where left(player,3)='QA-'").fetchone()["n"] == 10000
    with admin.open(Request(base + "/api/dashboard", headers={"Accept-Encoding": "gzip"})) as res:
        packed = res.read()
        assert res.headers.get("Content-Encoding") == "gzip" and len(packed) < 4400000
        raw = gzip.decompress(packed)
        assert len(json.loads(raw)["players"]) == 5009
        print("Dashboard size in bytes, original and compressed:", len(raw), len(packed))
    call("/api/logout", {})
    call("/api/dashboard", status=401)
    for _ in range(8):
        call("/api/login", dict(user="admin123", password="wrong"), 401)
    call("/api/login", dict(user="admin123", password=password), 429)
    print("5,000 results, 5,000 attendance updates, rollback, audit trail and login limits passed.")


if __name__ == "__main__":
    run(exercise)
