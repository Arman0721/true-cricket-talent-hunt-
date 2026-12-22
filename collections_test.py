"""End-to-end manual transfers, screenshot privacy, expiry and gateway recovery, offline."""
import os,base64,io,shutil,subprocess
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
        info=dashboard()["config"]
        post("/api/config",dict(version=info["version"],info=dict(info["info"],whatsapp="invalid")),400,True)
        admin.goto(base+"/admin/#settings")
        admin.wait_for_selector("#settings")
        admin.fill("#settings [name=whatsapp]","9000000000")
        with admin.expect_response(base+"/api/config") as saved:
            admin.click("#settings .whatsappSetting button")
        assert saved.value.ok
        import build
        for route,html in build.render(dashboard()["config"]).items():
            assert html.count('id="waToggle"')==1,route
        player.goto(base+"/trials/jaipur/")
        player.click("#waToggle")
        player.click(".waTopics button:nth-child(2)")
        assert player.locator("#waAnswer a").get_attribute("href")=="/status/"
        player.fill("#waText","Jaipur & Agra?")
        assert player.locator("#waChat").get_attribute("href")=="https://wa.me/919000000000?text=Jaipur%20%26%20Agra%3F"
        fits(player)
        if os.getenv("CHECKOUT_SHOTS"):
            player.screenshot(path="/tmp/tcth-chat.png")
        player.keyboard.press("Escape")
        assert player.is_hidden("#waPanel")
        print("WhatsApp admin settings, local answers and encoded message passed")
        r=post("/register",dict(name="Local sample",role="Bowler",fee=999,payment_plan="partial",
                state="Rajasthan",trials=["Jaipur"],email="",phone="9000000000"))
        credentials=dict(r,phone="9000000000")
        post("/receipt",credentials,400)
        assert "bank" not in post("/payment-status",r)
        player.goto(base+"/status/")
        player.fill("#lookup [name=player]",r["player"])
        player.click("#lookup button")
        player.click("#quickResult summary")
        player.fill("#resume input",credentials["phone"])
        player.click("#resume button")
        player.wait_for_selector("#selectBank")
        assert player.locator("a[href^='intent:']").count()==3
        fits(player)
        if os.getenv("CHECKOUT_SHOTS"):
            player.locator(".checkout").screenshot(path="/tmp/tcth-mobile.png")
            player.set_viewport_size({"width":1280,"height":920})
            player.locator(".checkout").screenshot(path="/tmp/tcth-desktop.png")
            player.set_viewport_size({"width":360,"height":844})
        assert not admin.locator("#showRefunds").count()
        post("/refund",credentials,410)
        post("/api/refund",{},410,True)
        order=post("/profile",credentials)
        assert 0 < order["expires_at"]-order["server_time"] <=300
        old=order["payment_id"]
        post("/renew",dict(credentials,payment_id=old),400)
        with database.connect() as db:
            db.execute("update tcth_live_payments set created=now()-interval '301 seconds' where payment_id=%s",(old,))
        player.reload()
        player.wait_for_selector("#renew")
        assert not player.locator("#paymentQR").count() and player.inner_text("#countdown")=="00:00"
        assert player.is_visible("#proof")
        player.click("#renew")
        player.wait_for_selector("#paymentQR")
        new=post("/profile",credentials)
        assert new["payment_id"]!=old
        assert new["expires_at"]==post("/profile",credentials)["expires_at"]
        print("Timer, reload, expiry, renewal and feature removal passed")
        from PIL import Image
        proof=io.BytesIO()
        Image.new("RGB",(400,720),"white").save(proof,"PNG")
        file=dict(name="sample.png",mimeType="image/png",buffer=proof.getvalue())
        player.click("#selectBank")
        player.get_by_text("000123456789",exact=True).wait_for()
        fits(player)
        assert not player.locator(".qr").count()
        player.set_input_files("#screenshot",file)
        player.fill("#proof input","IMPS00001234")
        player.click("#proof button")
        player.get_by_text("Payment under review").wait_for()
        admin.goto(base+"/gateway/admin/")
        player.get_by_text("Screenshot attached",exact=False).wait_for()
        admin.select_option("#method","bank")
        link=admin.locator(".proofLink").first
        link.wait_for()
        url=base+link.get_attribute("href")
        assert player.request.get(url).status==401
        result=admin.request.get(url)
        assert result.status==200 and result.headers["cache-control"]=="no-store"
        assert Image.open(io.BytesIO(result.body())).format=="WEBP"
        assert "has_proof" not in post("/payment-status",r)
        assert dashboard()["players"][0]["has_proof"]
        assert "refunds" not in ledger()
        fits(admin)
        admin.get_by_role("button",name="Approve",exact=True).click()
        admin.get_by_text("Approved",exact=True).last.wait_for()
        player.wait_for_selector("#print")
        post("/receipt",dict(credentials,phone="9999999999"),403)
        def receipt():
            with player.expect_download() as download:
                player.get_by_role("button",name="Download Receipt",exact=True).click()
            f=download.value
            assert f.suggested_filename==r["player"]+"-receipt.pdf"
            assert f.path().read_bytes().startswith(b"%PDF")
            if shutil.which("pdftotext"):
                text=subprocess.check_output(["pdftotext",str(f.path()),"-"]).decode()
                assert all(x in text for x in [r["player"],"Jaipur","Bowler","199","Local sample","1,198"])
                return text
        first=receipt()
        if first:assert "Due" in first and "CARD-01" not in first
        assert post("/payment-status",r)["received"]==199
        entry=dashboard()["players"][0]
        post("/api/ground",dict(id=entry["id"],revision=entry["revision"],paid=True,issued=True,
             method="Card",reference="CARD-01"),staff=True)
        second=receipt()
        if second:assert "CARD-01" in second and "Collected" in second
        print("PDF download after approval, mobile check, token and ground receipt passed")
        assert ledger()["totals"]==dict(collected=1198)
        assert any(row["provider"]=="ground" for row in ledger()["rows"])
        another=post("/register",dict(name="Late sample",role="Bowler",fee=999,payment_plan="full",
                state="Rajasthan",trials=["Jaipur"],email="",phone="9000000001"))
        late=dict(another,phone="9000000001")
        active=post("/profile",late)
        pid=active["payment_id"]
        with database.connect() as db:
            db.execute("update tcth_live_payments set created=now()-interval '301 seconds' where payment_id=%s",(pid,))
        assert "uri" not in post("/profile",late)
        post("/payment",dict(late,payment_id=pid,utr="123456789012",screenshot="data:,abcd"),400)
        assert post("/payment-status",another)["payment"]=="Unpaid"
        post("/payment",dict(late,payment_id=pid,utr="123456789012"))
        screenshot="data:image/png;base64,"+base64.b64encode(file["buffer"]).decode()
        post("/proof",dict(credentials,payment_id=pid,screenshot=screenshot),400)
        assert post("/proof",dict(late,payment_id=pid,screenshot=screenshot))["has_proof"]
        post("/proof",dict(late,payment_id=pid,screenshot=screenshot),400)
        assert post("/payment-status",another)["payment"]=="Under review"
        admin.goto(base+"/admin/#payments")
        admin.wait_for_selector(".paymentItem .proofLink")
        assert not errors,errors
        print("Mobile bank transfer, ground fee, admin-only screenshot, invalid images, ownership, late UTR and attachment passed")
        admin.goto(base+"/admin/#registrations")
        admin.wait_for_selector("[data-delete]")
        admin.click(f'[data-delete="{entry["id"]}"]')
        admin.fill("#purge input","wrong-password")
        admin.click("#purge button")
        admin.wait_for_selector("#recordError:not(:empty)")
        assert len(dashboard()["players"])==2
        post("/api/delete",{},401)
        post("/api/delete",dict(id=entry["id"],player=entry["player"],revision=entry["revision"],password=password),400,True)
        if os.getenv("CHECKOUT_SHOTS"):
            admin.screenshot(path="/tmp/tcth-delete.png")
        admin.fill("#purge input",password)
        admin.click("#purge button")
        admin.wait_for_selector(f'[data-delete="{entry["id"]}"]',state="detached")
        assert len(dashboard()["players"])==1 and ledger()["totals"]["collected"]==1198
        post("/receipt",credentials,403)
        post("/payment-status",r,404)
        with database.connect() as db:
            row=db.execute("select * from registrations where id=%s",(entry["id"],)).fetchone()
            assert not row["phone"] and row["status"]=="Deleted" and row["archived"]
        pending=dashboard()["players"][0]
        post("/api/delete",dict(id=pending["id"],player=pending["player"],revision=pending["revision"],password=password),staff=True)
        free=post("/register",dict(name="Unpaid",role="Bowler",fee=999,payment_plan="full",
                state="Rajasthan",trials=["Jaipur"],email="",phone="9000000001"))
        unpaid=dashboard()["players"][0]
        post("/api/delete",dict(id=unpaid["id"],player=free["player"],revision=unpaid["revision"],password=password),staff=True)
        assert not dashboard()["players"] and not errors,errors
        print("Admin-only deletion, password and stale revision checks, receipt revocation and financial retention passed")
        browser.close()


if __name__=="__main__":
    run(exercise)
