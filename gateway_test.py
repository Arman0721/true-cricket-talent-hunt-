"""Exercise the Vercel YouPI sandbox on an isolated PostgreSQL cluster."""

import base64
import io
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from smoke_test import run


def exercise(base, password):
    import zxingcpp
    from PIL import Image
    from playwright.sync_api import sync_playwright

    import database
    import gateway_core
    import server

    server.Site.log_message = lambda *args: None
    if os.getenv("GATEWAY_REMOTE_TEST"):
        gateway_core.__file__ = str(Path.cwd() / "unavailable" / "gateway_core.py")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        ctx = browser.new_context()
        page = ctx.new_page()
        admin = ctx.new_page()
        errors = []
        for item in [page, admin]:
            item.on("pageerror", lambda e: errors.append(str(e)))
            item.set_default_timeout(18000)

        def capture(p, name):
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), name
            if os.getenv("GATEWAY_SHOTS"):
                p.screenshot(path=str(Path(os.getenv("GATEWAY_SHOTS")) / (name + ".png")), full_page=True)

        def post(body, code=200):
            r = ctx.request.post(base + "/api/gateway", data=body)
            assert r.status == code, (r.status, r.text()[:100])
            return r.json()

        def rows():
            return ctx.request.get(base + "/api/gateway").json()["rows"]

        assert ctx.request.get(base + "/api/gateway").status == 401
        post({"action": "start"}, 401)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + "/gateway/")
        page.wait_for_selector("#login")
        capture(page, "login-mobile")
        page.fill("[name=user]", "admin123")
        page.fill("[name=password]", password)
        page.click("#login button")
        page.wait_for_selector("#start")
        old = ctx.request.get(base + "/api/dashboard").json()
        assert not rows()
        admin.goto(base + "/gateway/admin/?mode=test")
        admin.wait_for_selector("#pause")
        admin.click("#pause")
        admin.get_by_text("Resume testing").wait_for()
        post({"action": "start"}, 400)
        admin.click("#pause")
        admin.get_by_text("Pause testing").wait_for()
        post(
            {
                "action": "start",
                "role": "Bowler",
                "plan": "full",
                "key": "a" * 32,
                "amount": 1,
                "ground": 0,
            },
            400,
        )
        for role, plan, amount in [
            ("Bowler", "partial", 199),
            ("Batsman", "full", 999),
            ("All-rounder", "full", 1199),
        ]:
            page.select_option("#role", role)
            page.click("#" + plan)
            with page.expect_response(
                lambda r: r.url.endswith("/api/gateway") and r.request.method == "POST"
            ) as answer:
                page.click("#start")
            assert answer.value.ok, answer.value.text()[:120]
            data = answer.value.json()
            again = post(answer.value.request.post_data_json)
            assert again["id"] == data["id"]
            assert data["amount"] == amount
            fields = parse_qs(
                urlsplit(
                    zxingcpp.read_barcode(Image.open(io.BytesIO(base64.b64decode(data["qr"])))).text
                ).query
            )
            assert fields["pa"] == [gateway_core.ACCOUNT] and fields["am"] == [f"{amount}.00"]
            page.wait_for_selector("#submit")
            page.reload()
            page.wait_for_selector("#submit")
            assert page.inner_text("#paymentId") == data["id"]
            capture(page, "receipt" + str(amount))
            ref = {"id": data["id"], "reference": data["reference"]}
            post(dict(action="approve", **ref), 400)
            post({"action": "submit", "id": data["id"], "reference": "wrong"}, 400)
            server.ready = False
            page.click("#submit")
            page.locator("#state").get_by_text("Under review").wait_for()
            assert post(dict(action="submit", **ref))["state"] == "Under review"
            admin.click("#refresh")
            admin.wait_for_selector(".entry button")
            capture(admin, "admin" + str(amount))
            decision = "Decline" if amount == 999 else "Approve"
            admin.get_by_role("button", name=decision, exact=True).click()
            admin.wait_for_selector(".entry button", state="detached")
            state = "Declined" if amount == 999 else "Approved"
            assert rows()[0]["state"] == state
            post(dict(action="approve" if decision == "Decline" else "decline", **ref), 400)
            page.evaluate("sync()")
            page.locator("#state").get_by_text(state).wait_for()
            page.set_viewport_size({"width": 1440, "height": 900})
            admin.set_viewport_size({"width": 390 if amount == 199 else 1440, "height": 844})
            print("Passed", role, amount, state, flush=True)

        assert len(rows()) == 3
        now = ctx.request.get(base + "/api/dashboard").json()
        assert all(now[k] == old[k] for k in ("config", "players", "events", "rev"))
        with database.connect() as db:
            assert db.execute("select count(*) as n from tcth_youpi_tests").fetchone()["n"] == 3
        admin.set_viewport_size({"width": 1440, "height": 880})
        admin.goto(base + "/admin/")
        admin.click('nav [data-tab="3"]')
        admin.wait_for_selector(".gatewayVendor")
        capture(admin, "vendor")
        admin.click('.gatewayVendor a[href="/gateway/admin/"]')
        admin.click("#exit")
        admin.wait_for_selector("#login")
        assert ctx.request.get(base + "/api/gateway").status == 401
        assert not errors, errors
        browser.close()
        print("Isolation, login, vendor links, duplicate and conflict checks passed.")


if __name__ == "__main__":
    run(exercise)
