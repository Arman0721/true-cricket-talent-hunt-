"""Browser + API integration checks against disposable data only. No transfers."""

import base64
import io
import os
from urllib.parse import parse_qs, urlsplit

from smoke_test import run


def exercise(base, password):
    import zxingcpp
    from PIL import Image
    from playwright.sync_api import sync_playwright

    import database
    import server

    server.Site.log_message = lambda *a: None
    assert not database.dsn and database.folder.parent.name.startswith(".pgtest-")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        admin = browser.new_page(viewport={"width": 1380, "height": 940})
        player = browser.new_page(viewport={"width": 390, "height": 845})
        errors = []
        admin.on("dialog", lambda d: d.accept())
        for p in (admin, player):
            p.set_default_timeout(20000)
            p.on("pageerror", lambda err: errors.append(str(err)))

        def post(path, obj, code=200, staff=False):
            res = (admin if staff else player).request.post(base + path, data=obj)
            assert res.status == code, (path, res.status, res.text()[:135])
            return res.json()

        def config():
            return admin.request.get(base + "/api/dashboard").json()["config"]

        def switch(provider, enabled=True):
            admin.fill("#gateSwitch [name=password]", password)
            selector = f"#gateSwitch [value={provider}]"
            with admin.expect_response(base + "/api/provider") as response:
                admin.click(selector)
            assert response.value.ok, response.value.text()
            admin.locator(selector).filter(has_text="Disable" if enabled else "Enable").wait_for()
            c = config()
            assert c["provider"] == provider and c["merchant"]["enabled"] == enabled
            assert c["accounts"] == accounts

        def register(name, role, fee, plan):
            info = {
                "name": name,
                "role": role,
                "fee": fee,
                "payment_plan": plan,
                "phone": "9000000000",
                "email": "",
                "state": "Rajasthan",
                "trials": ["Jaipur"],
            }
            return dict(**post("/register", info), phone=info["phone"])

        def qr(entry, provider, expected):
            profile = post("/profile", entry)
            assert (
                profile["provider"] == provider
                and profile["payment_id"] == post("/profile", entry)["payment_id"]
            )
            decoded = zxingcpp.read_barcode(Image.open(io.BytesIO(base64.b64decode(profile["qr"])))).text
            params = parse_qs(urlsplit(decoded).query)
            assert (
                params["am"] == [f"{expected}.00"]
                and params["pa"] == ["sample@qa"]
                and params["cu"] == ["INR"]
            )
            if provider == "youpi":
                assert params["tr"] == [profile["payment_id"]]
            return dict(
                **entry, payment_id=profile["payment_id"], amount=expected, recipient=profile["upi"]
            )

        assert player.request.get(base + "/api/live-payments").status == 401
        post("/api/provider", {}, 401)
        post("/api/login", {"user": "admin123", "password": password}, staff=True)
        accounts = [{"upi": "sample@qa", "name": "QA Demo", "vendor": "Saved account", "qr": ""}]
        post(
            "/api/merchant",
            {
                "version": config()["version"],
                "accounts": accounts,
                "enabled": True,
                "active": 0,
                "password": password,
            },
            staff=True,
        )
        initial = config()
        post(
            "/api/provider",
            {"version": initial["version"], "provider": "youpi", "enabled": True, "password": "wrong"},
            400,
            True,
        )
        first = register("First sample", "Bowler", 999, "full")
        old = qr(first, "direct", 999)
        admin.goto(base + "/admin/#upi")
        switch("youpi")
        post(
            "/api/provider",
            {"version": initial["version"], "provider": "direct", "enabled": True, "password": password},
            400,
            True,
        )
        post("/payment", dict(**old, utr="111111111111"))
        second = register("Second sample", "All-rounder", 1199, "partial")
        proof = qr(second, "youpi", 199)
        post("/payment", dict(proof, payment_id=old["payment_id"], utr="222222222222"), 400)
        post("/payment", dict(proof, amount=999, utr="222222222222"), 409)
        post("/payment", dict(proof, utr="111111111111"), 409)
        switch("youpi", False)
        paused = post("/profile", second)
        assert "qr" not in paused and paused["payment_id"] == proof["payment_id"]
        post("/payment", dict(proof, utr="222222222222"))
        switch("direct")
        third = register("Third sample", "All-rounder", 1199, "full")
        qr(third, "direct", 1199)
        switch("youpi")
        qr(third, "youpi", 1199)
        print("Both providers, pause, old receipts, amounts and duplicate protection passed", flush=True)
        admin.set_viewport_size({"width": 390, "height": 840})
        assert admin.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        admin.click('.gatewayVendor a[href="/gateway/admin/"]')
        admin.wait_for_selector(".entry")
        for ident, decision in [(old, "Decline"), (proof, "Approve")]:
            card = admin.locator(".entry").filter(has_text=ident["payment_id"])
            with admin.expect_response(base + "/api/verify") as res:
                card.get_by_role("button", name=decision).click()
            assert res.value.ok
            card.get_by_text(decision + "d", exact=True).wait_for()
            status = post("/payment-status", {"player": ident["player"]})
            assert status["payment"] == decision + "d"
        assert post("/payment-status", second)["ground_fee"] == 1199
        player.goto(base + "/status/")
        player.fill("#lookup [name=player]", third["player"])
        player.click("#lookup button")
        player.click("#quickResult summary")
        player.fill("#resume input", third["phone"])
        player.click("#resume button")
        player.wait_for_selector(".youpiReceipt")
        assert player.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        player.fill("#proof input", "333333333333")
        player.click("#proof button")
        player.get_by_text("Payment under review", exact=True).wait_for()
        admin.goto(base + "/admin/")
        admin.click("#adminMenu")
        admin.click('[data-tab="2"]')
        admin.locator(".paymentItem").filter(has_text="333333333333").get_by_text(
            "Approve", exact=True
        ).click()
        player.wait_for_selector("#print")
        assert post("/payment-status", third)["registration"] == "Confirmed"
        assert not errors, errors
        print("Live ledger, manual review, player checkout and automatic status refresh passed")
        browser.close()


if __name__ == "__main__":
    run(exercise)
