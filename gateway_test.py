"""PhonePe v2 browser and integration tests against isolated PostgreSQL and simulated HTTPS."""
import hashlib
import json
import os
import time
from unittest.mock import patch

from smoke_test import run


def exercise(base, password):
    import phonepe
    import server
    import database
    from playwright.sync_api import sync_playwright

    assert not database.dsn and database.folder.parent.name.startswith(".pgtest-")
    server.Site.log_message = lambda *args: None
    fixture = {"PHONEPE_" + k: "mock" + k for k in phonepe.FIELDS}
    fixture["PHONEPE_CLIENT_VERSION"] = "1"
    orders = {}

    class FakePhonePe:
        def __init__(self, host, timeout):
            assert host == "api.phonepe.com"
            self.status = 200

        def request(self, method, path, body, headers):
            if path == phonepe.AUTH:
                assert b"client_secret=mockCLIENT_SECRET" in body and method == "POST"
                self.obj = dict(access_token="local", token_type="O-Bearer", expires_at=time.time()+500)
                return
            assert headers["Authorization"] == "O-Bearer local"
            if path == phonepe.BASE + "/pay":
                data = json.loads(body)
                assert method == "POST" and data["paymentFlow"]["type"] == "PG_CHECKOUT"
                pid = data["merchantOrderId"]
                assert pid not in orders
                orders[pid] = dict(orderId="OMO"+pid, amount=data["amount"], state="PENDING", paymentDetails=[])
                self.obj = dict(**orders[pid], expireAt=int(time.time()+1200)*1000,
                                redirectUrl="https://mercury.phonepe.com/transact/"+pid)
            else:
                assert method == "GET" and path.endswith("/status?details=true")
                self.obj = orders[path.split("/")[-2]]

        def getresponse(self):
            return self

        def read(self, limit):
            return json.dumps(self.obj).encode()

        def close(self):
            pass

    with patch.dict(os.environ, fixture), patch.object(phonepe, "HTTPSConnection", FakePhonePe), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        staff = browser.new_page(viewport={"width": 390, "height": 844})
        player = browser.new_page(viewport={"width": 390, "height": 844})
        errors = []
        staff.on("dialog", lambda d: d.accept())
        for page in (staff,player):
            page.set_default_timeout(14000)
            page.on("pageerror", lambda e: errors.append(str(e)))

        def post(path, body, code=200, staff_only=False, headers=None):
            api = (staff if staff_only else player).request
            response = api.post(base + path, data=body, headers=headers)
            assert response.status == code, (path, response.status, response.text()[:100])
            return response.json()

        def dashboard():
            return staff.request.get(base+"/api/dashboard").json()

        def register(plan="partial"):
            row = post("/register",dict(name="QA Player", phone="9000000000", email="", state="Rajasthan",
                role="All-rounder", trials=["Jaipur"], fee=1199, payment_plan=plan))
            return dict(**row,phone="9000000000")

        def complete(pid, txn, mode="UPI_QR"):
            order = orders[pid]
            order.update(state="COMPLETED", paymentDetails=[dict(transactionId=txn,paymentMode=mode,
                         amount=order["amount"],state="COMPLETED")])

        def webhook(pid, code=200, auth=True, **overrides):
            order = orders[pid]
            data = dict(merchantOrderId=pid,orderId=order["orderId"],amount=order["amount"],
                        merchantId=phonepe.env("MERCHANT_ID"),state="COMPLETED")
            data.update(overrides)
            signature = hashlib.sha256(b"mockWEBHOOK_USERNAME:mockWEBHOOK_PASSWORD").hexdigest()
            post(phonepe.WEBHOOK, dict(event="checkout.order.completed",payload=data), code,
                 headers={"Authorization": signature if auth else "invalid"})

        assert staff.request.get(base+"/api/gateway").status == 410
        player.goto(base+"/gateway/")
        assert "/status/" in player.url
        post("/api/login",dict(user="admin123",password=password),staff_only=True)
        with patch.dict(os.environ, {"PHONEPE_CLIENT_SECRET":""}):
            post("/api/provider",dict(provider="phonepe",enabled=True,version=dashboard()["config"]["version"],
                 password=password),400,True)
            staff.goto(base+"/admin/#upi")
            staff.wait_for_selector("#gateSwitch")
            assert staff.is_disabled("[value=phonepe]")
            assert staff.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        staff.reload()
        staff.fill("#gateSwitch [name=password]",password)
        staff.click("#gateSwitch [value=phonepe]")
        staff.locator("#gateSwitch [value=phonepe]").filter(has_text="Disable").wait_for()
        assert "mockCLIENT_SECRET" not in json.dumps(dashboard())
        row = register()
        post("/phonepe/start",dict(row,amount=199,phone="9000000001"),403)
        post("/phonepe/start",dict(row,amount=1),400)
        player.goto(base+"/status/")
        player.fill("#lookup [name=player]",row["player"])
        player.click("#lookup button")
        player.click("#quickResult summary")
        player.fill("#resume input",row["phone"])
        player.click("#resume button")
        player.route("https://mercury.phonepe.com/**", lambda r: r.fulfill(status=200,body="Local payment page"))
        player.click("#phonepePay")
        player.wait_for_url("https://mercury.phonepe.com/**")
        pid = player.url.split("/")[-1]
        assert orders[pid]["amount"] == 19900
        assert post("/phonepe/start",dict(row,amount=199))["id"] == pid
        assert len(orders) == 1
        webhook(pid,401,False)
        webhook(pid,400,merchantId="wrong")
        webhook(pid,503)
        assert post("/payment-status",row)["payment"] == "Pending"
        player.goto(base+"/status/#payment")
        player.wait_for_selector("#phonepePay")
        assert not player.locator("#proof").count()
        assert player.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        complete(pid,"OM01")
        orders[pid]["paymentDetails"][0]["amount"]=1
        webhook(pid,400)
        assert post("/payment-status",row)["payment"] == "Pending"
        complete(pid,"OM01")
        webhook(pid)
        webhook(pid)
        player.wait_for_selector("#print")
        status = post("/payment-status",row)
        assert status["payment"]=="Approved" and status["ground_fee"]==1199 and status["verified"]
        assert "OM01" not in json.dumps(status)
        admin = dashboard()
        assert admin["players"][0]["payment_id"]==pid
        assert sum(e["action"]=="PhonePe Approved" for e in admin["events"])==1
        post("/phonepe/start",dict(row,amount=199),400)
        post("/api/manual-payment",dict(id=admin["players"][0]["id"],revision=admin["players"][0]["revision"],
             payment="Unpaid", fee=1199),400,True)
        print("SHA verification, status validation, replay safety and mobile token checkout passed")
        second = register("full")
        start = lambda:post("/phonepe/start",dict(second,amount=1199))["id"]
        failed = start()
        orders[failed]["state"]="FAILED"
        assert post("/phonepe/check",second)["state"]=="Failed"
        assert post("/payment-status",second)["payment"]=="Failed"
        retry = start()
        assert retry!=failed and orders[retry]["amount"]==119900
        complete(retry,"OM02","NET_BANKING")
        staff.goto(base+"/gateway/admin/?mode=test")
        staff.get_by_role("button",name="Check status").click()
        staff.get_by_text("PhonePe status · Approved").wait_for()
        assert "Test checkout" not in staff.inner_text("body")
        assert staff.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        assert post("/payment-status",second)["registration"]=="Confirmed"
        assert not errors,errors
        print("Full payment, failure/retry, net banking, status recheck and mobile ledger passed")
        browser.close()


if __name__ == "__main__":
    run(exercise)
