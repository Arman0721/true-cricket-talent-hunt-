"""Check the Vercel entry point with no DB, then with an isolated PostgreSQL DSN."""
import json
import os
import secrets
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, Request
from smoke_test import check_site


def run():
    for key in tuple(os.environ):
        if key.endswith(("DATABASE_URL", "DATABASE_URL_UNPOOLED", "POSTGRES_URL", "POSTGRES_URL_NON_POOLING")) or key in ("PGHOST", "POSTGRES_HOST", "NEON_URL", "TCTH_ADMIN_PASSWORD", "DB_FILE", "VERCEL"):
            os.environ.pop(key, None)
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix=".pgtest-", dir=root) as work:
        os.environ["PG_WORK"] = str(Path(work) / "db")
        import database
        import neon_config
        from psycopg.conninfo import conninfo_to_dict
        test_url = "postgresql://example:sample@host.neon.tech/dummy?channel_binding=require"
        for key in neon_config.URL_KEYS:
            dsn = neon_config.connection_string({key: test_url})
            fields = conninfo_to_dict(neon_config.validated_dsn(dsn))
            assert fields["sslmode"] == "require" and fields["channel_binding"] == "require"
        for keys in neon_config.FIELDS.values():
            parts = dict(zip(keys, ["host.neon.tech", "dummy", "example", "a/b & c", "5432"]))
            assert conninfo_to_dict(neon_config.connection_string(parts))["password"] == "a/b & c"
        os.environ["VERCEL"] = "1"
        import server
        assert not database.folder.exists()
        assert issubclass(server.handler, BaseHTTPRequestHandler)

        # Vercel Runtime wraps the exported class and owns handle_request().
        class Wrapped(server.handler):
            def handle_request(self):
                getattr(self, "do_" + self.command)()

            def handle_one_request(self):
                self.raw_requestline = self.rfile.readline(65537)
                if self.raw_requestline and self.parse_request():
                    self.handle_request()
                self.close_connection = True

        with ThreadingHTTPServer(("127.0.0.1", 0), Wrapped) as app:
            threading.Thread(target=app.serve_forever, daemon=True).start()
            try:
                base = f"http://127.0.0.1:{app.server_port}"
                client = build_opener(ProxyHandler({}))
                for path in ["/", "/admin/", "/status/", "/logo.svg", "/style.css", "/app.js"]:
                    with client.open(base + path, timeout=5) as res:
                        assert res.read()
                assert client.open(Request(base + "/", method="HEAD")).status == 200
                try:
                    client.open(base + "/api/dashboard")
                except HTTPError as error:
                    assert error.code == 503 and b"PostgreSQL" in error.read()
                else:
                    raise AssertionError("Dashboard must require a configured database")
                assert not database.folder.exists()
                del os.environ["VERCEL"]
                database.start()
                os.environ["VERCEL"] = "1"
                database.dsn = f"host={database.folder} user=cricket dbname=postgres"
                try:
                    client.open(base + "/api/dashboard")
                except HTTPError as error:
                    assert error.code == 503 and b"TCTH_ADMIN_PASSWORD" in error.read()
                else:
                    raise AssertionError("The first setup needs a private password")
                password = secrets.token_urlsafe(24)
                os.environ["TCTH_ADMIN_PASSWORD"] = password
                check_site(base, password)
                login = Request(base + "/api/login",
                                json.dumps(dict(user="admin123", password=password)).encode(),
                                headers={"Content-Type": "application/json"})
                cookie = client.open(login).headers["Set-Cookie"].split(";")[0]
                # Simulate upgrading an existing six-table deployment with active sessions.
                assert database.dsn.startswith(f"host={database.folder} ")
                with database.connect() as db:
                    db.execute("drop table tcth_login_limits, tcth_submissions")
                server.ready = False
                del os.environ["TCTH_ADMIN_PASSWORD"]
                server.ensure_ready()
                with database.connect() as db:
                    assert db.execute("select count(*) as n from pg_class where relname in ('tcth_login_limits','tcth_submissions') and relrowsecurity").fetchone()["n"] == 2
                dashboard = Request(base + "/api/dashboard", headers={"Cookie": cookie})
                assert len(json.load(client.open(dashboard))["players"]) == 8
                client.open(Request(base + "/api/logout", b"{}",
                                    headers={"Cookie": cookie, "Content-Type": "application/json"}))
                try:
                    client.open(dashboard)
                except HTTPError as error:
                    assert error.code == 401
                else:
                    raise AssertionError("Logged out session is still valid")
                with database.connect() as db:
                    assert db.execute("select count(*) as n from registrations").fetchone()["n"] == 8
                print("Vercel handler, fallback, managed database and cold restart passed.")
            finally:
                app.shutdown()
                if (database.folder / "postmaster.pid").exists():
                    subprocess.run([database.binpath / "pg_ctl", "-D", database.folder,
                                    "-w", "stop"], check=True)


if __name__ == "__main__":
    run()
