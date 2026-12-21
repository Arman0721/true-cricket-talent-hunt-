"""Exercise a fresh setup against temporary data, with no external payment calls."""
import json
import os
import secrets
import subprocess
import tempfile
import threading
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, Request


def run(check=None):
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix=".pgtest-", dir=root) as work:
        os.environ["PG_WORK"] = str(Path(work) / "db")
        for key in tuple(os.environ):
            if key.endswith(("DATABASE_URL", "DATABASE_URL_UNPOOLED", "POSTGRES_URL", "POSTGRES_URL_NON_POOLING")) or key in ("PGHOST", "POSTGRES_HOST", "NEON_URL", "DB_FILE", "VERCEL"):
                os.environ.pop(key, None)
        password = secrets.token_urlsafe(24)
        os.environ["TCTH_ADMIN_PASSWORD"] = password
        import database
        try:
            import server
            with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Site) as app:
                threading.Thread(target=app.serve_forever, daemon=True).start()
                try:
                    (check or check_site)(f"http://127.0.0.1:{app.server_port}", password)
                finally:
                    app.shutdown()
        finally:
            if (database.folder / "postmaster.pid").exists():
                subprocess.run([database.binpath / "pg_ctl", "-D", database.folder,
                                "-w", "stop"], check=True)


def check_site(base, password):
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def request(path, body=None):
        req = Request(base + path, json.dumps(body).encode() if body else None,
                      headers={"Content-Type": "application/json"})
        with client.open(req, timeout=10) as res:
            return json.load(res) if res.headers.get_content_type() == "application/json" else res.read()

    for path in ["/", "/admin/", "/policies/", "/trials/agra/", "/status/", "/logo.svg"]:
        assert request(path)
    request("/api/login", dict(user="admin123", password=password))
    data = request("/api/dashboard")
    assert not data["players"] and not data["config"]["merchant"]["enabled"]
    assert request("/api/result-template.xlsx").startswith(b"PK")
    request("/api/merchant", dict(version=data["config"]["version"], password=password,
            active=0, enabled=True, accounts=[dict(name="Test", vendor="Test", upi="demo@invalid")]))
    for role, fee in request("/options")["fees"].items():
        for plan in ("full", "partial"):
            phone = "9" + str(secrets.randbelow(10**9)).zfill(9)
            entry = request("/register", dict(name="Test Player", state="Rajasthan",
                email="", phone=phone, trials=["Jaipur"], role=role, fee=fee, payment_plan=plan))
            profile = request("/profile", dict(player=entry["player"], phone=phone))
            online = 199 if plan == "partial" else fee
            assert profile["online"] == online and profile["qr"]
            assert f"am={online}.00" in profile["uri"]
            status = request("/payment-status", entry)
            assert status["ground_fee"] == (fee if plan == "partial" else 0)
    # Simulate an original ID in this isolated database only.
    import database
    old_id = "TCT-" + secrets.token_hex(8).upper()
    with database.connect() as db:
        db.execute("update registrations set player=%s where player=%s", (old_id, entry["player"]))
    legacy = request("/payment-status", dict(player=old_id.lower()))
    assert legacy == status and "phone" not in legacy and "utr" not in legacy
    print("Fresh setup, admin, Excel, registration, QR and both status ID formats passed.")


if __name__ == "__main__":
    run()
