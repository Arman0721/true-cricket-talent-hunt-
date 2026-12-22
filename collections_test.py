"""End-to-end manual transfers, refund recording and gateway recovery, offline."""
import os
from smoke_test import run


def exercise(base,password):
    import database
    import server
    from playwright.sync_api import sync_playwright
    assert not database.dsn and database.folder.parent.name.startswith(".pgtest-")
    server.Site.log_message=lambda *args:None
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        admin=browser.new_page(viewport={"width":390,"height":844})
        player=browser.new_page(viewport={"width":360,"height":844},user_agent="Android")
        admin.on("dialog",lambda d:d.accept())
        errors=[]
        for p in (admin,player):
            p.set_default_timeout(14000)
            p.on("pageerror",lambda e:errors.append(str(e)))

        def post(path,data,code=200,staff=False):
            r=(admin if staff else player).request.post(base+path,data=data)
            assert r.status==code,(path,r.status,r.text()[:200])
            return r.json()

        def ledger():
            return admin.request.get(base+"/api/live-payments").json()

        def dashboard():
            return admin.request.get(base+"/api/dashboard").json()

        def fits(page):
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")

        admin.route("**/gateway.js*",lambda r:r.abort())
        admin.goto(base+"/gateway/admin/")
        assert admin.is_visible("#retry") and admin.is_visible("a[href='/admin/#payments']")
        assert "?v=" in admin.locator("script[src*='gateway.js']").get_attribute("src")
        admin.unroute("**/gateway.js*")
        admin.route("**/api/live-payments",lambda r:r.fulfill(status=503,body="Unavailable"))
        admin.reload()
        admin.get_by_text("Payments are temporarily unavailable.",exact=False).wait_for()
        admin.unroute("**/api/live-payments")
        admin.click("#retry")
        admin.fill("#login [name=user]","admin123")
        admin.fill("#login [name=password]",password)
        admin.click("#login button")
        admin.wait_for_selector("#dashboard")
        fits(admin)
        print("Blocked scripts, failed API, retry and sign-in passed")
        post("/api/merchant",dict(version=dashboard()["config"]["version"],password=password,
            accounts=[dict(name="Sample",vendor="Sample",upi="sample@qa")],enabled=True,active=0),staff=True)
        post("/api/bank",{},401)
        admin.goto(base+"/admin/#upi")
        admin.wait_for_selector("#transfers")
        for k,v in dict(name="Sample Payee",bank="Sample Bank",number="000123456789",confirm="000123456789",
                        ifsc="TEST0123456",password=password).items():
            admin.fill("#transfers [name="+k+"]",v)
        admin.check("#transfers [name=enabled]")
        with admin.expect_response(base+"/api/bank") as saved:
            admin.click("#transfers [type=submit]")
        assert saved.value.ok
        admin.wait_for_selector("#removeBank")
        fits(admin)
        assert ledger()["bank"]
        r=post("/register",dict(name="Local sample",role="Bowler",fee=999,payment_plan="partial",
                state="Rajasthan",trials=["Jaipur"],email="",phone="9000000000"))
        credentials=dict(r,phone="9000000000")
        assert "bank" not in post("/payment-status",r)
        player.goto(base+"/status/")
        player.fill("#lookup [name=player]",r["player"])
        player.click("#lookup button")
        player.click("#quickResult summary")
        player.fill("#resume input",credentials["phone"])
        player.click("#resume button")
        player.wait_for_selector("#selectBank")
        assert player.locator("a[href^='intent:']").count()==3
        player.click("#selectBank")
        player.get_by_text("000123456789",exact=True).wait_for()
        fits(player)
        assert not player.locator(".qr").count()
        player.fill("#proof input","IMPS00001234")
        player.click("#proof button")
        player.get_by_text("Payment under review").wait_for()
        admin.goto(base+"/gateway/admin/")
        admin.select_option("#method","bank")
        admin.get_by_role("button",name="Approve",exact=True).click()
        admin.get_by_text("Approved",exact=True).last.wait_for()
        player.wait_for_selector("#print")
        assert post("/payment-status",r)["received"]==199
        player.click(".refundBox summary")
        player.fill("#refundRequest [name=amount]","100")
        player.fill("#refundRequest [name=reason]","Schedule change")
        player.click("#refundRequest button")
        player.get_by_text("Refund #1 · Requested").wait_for()
        post("/refund",dict(credentials,amount=10,reason="Duplicate"),400)
        post("/api/refund",dict(action="Approved",id=1,state="Requested"),401)
        admin.reload()
        admin.click("#showRefunds")
        admin.click("#refundRows button:text-is('Approve')")
        admin.click("#refundForm [type=submit]")
        admin.get_by_text("Record return",exact=True).wait_for()
        assert post("/payment-status",r)["refunded"]==0
        post("/api/refund",dict(action="Returned",id=1,state="Approved",password=password,
             method="Bank transfer",reference="IMPS00001234"),400,True)
        admin.get_by_text("Record return",exact=True).click()
        admin.fill("#refundForm [name=reference]","123456789123")
        admin.fill("#refundForm [name=password]",password)
        admin.click("#refundForm [type=submit]")
        player.get_by_text("Refund #1 · Returned").wait_for()
        assert post("/payment-status",r)["refunded"]==100
        assert ledger()["totals"]==dict(collected=199,returned=100)
        fits(admin)
        post("/refund",dict(credentials,amount=100,reason="Too much"),400)
        post("/api/refund",dict(action="request",player=r["player"],amount=99,reason="Remaining"),staff=True)
        post("/api/refund",dict(action="Approved",id=2,state="Requested"),staff=True)
        post("/api/refund",dict(action="Returned",id=2,state="Approved",method="UPI",reference="123456789123",
             password=password),409,True)
        post("/api/refund",dict(action="Declined",id=2,state="Approved"),staff=True)
        assert post("/payment-status",r)["refund_state"]=="Declined"
        entry=dashboard()["players"][0]
        post("/api/ground",dict(id=entry["id"],revision=entry["revision"],paid=True,issued=True,
             method="Card",reference="CARD-01"),staff=True)
        assert ledger()["totals"]==dict(collected=1198,returned=100)
        assert any(row["provider"]=="ground" for row in ledger()["rows"])
        post("/api/refund",dict(action="request",player=r["player"],amount=1098,reason="Return balance"),staff=True)
        post("/api/refund",dict(action="Approved",id=3,state="Requested"),staff=True)
        post("/api/refund",dict(action="Returned",id=3,state="Approved",method="Bank transfer",
             reference="NEFT00000002",password=password),staff=True)
        assert post("/payment-status",r)["refunded"]==1198
        post("/refund",dict(credentials,amount=1,reason="Too much"),400)
        assert not errors, errors
        print("Mobile bank payment, token approval, refund requests, completion, duplicate and over-refund guards, ground payment passed")
        browser.close()


if __name__=="__main__":
    run(exercise)
