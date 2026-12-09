"""Production settings and real HTTP proxy tests, on disposable CI infrastructure only."""

import os
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import httpx
import psycopg

BASE = "http://127.0.0.1:10001"
HEADERS = {"X-Harmony-Admin": "1", "X-Forwarded-Proto": "https"}
PASSWORD = os.environ["ADMIN_PASSWORD"]
dsn = os.environ["DATABASE_URL"]
parsed = urlsplit(dsn)
if parsed.hostname != "127.0.0.1" or parsed.path != "/harmony_profile" or parsed.query:
    raise RuntimeError("Production profile requires a disposable local database")
with psycopg.connect(dsn) as con:
    assert con.info.host == "127.0.0.1" and con.info.dbname == "harmony_profile"
    role = con.execute(
        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls FROM pg_roles WHERE rolname=current_user"
    ).fetchone()
    assert role == (False, False, False, False), role

with httpx.Client(base_url=BASE, timeout=15, headers=HEADERS) as client:
    r = client.get("/api/menu")
    assert r.status_code == 200 and len(r.json()["products"]) == 48
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["strict-transport-security"] == "max-age=31536000"
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/api/admin/menu").status_code == 401

    # A trusted proxy appends the real client IP; an injected leftmost IP is ignored.
    for i in range(5):
        r = client.post(
            "/api/admin/login",
            headers={"X-Forwarded-For": f"203.0.113.{i + 1}, 198.51.100.10"},
            json={"password": "invalid-test-value"},
        )
        assert r.status_code == 401, r.status_code
    r = client.post(
        "/api/admin/login",
        headers={"X-Forwarded-For": "203.0.113.99, 198.51.100.10"},
        json={"password": PASSWORD},
    )
    assert r.status_code == 429 and r.headers.get("retry-after")
    r = client.post(
        "/api/admin/login",
        headers={"X-Forwarded-For": "198.51.100.11"},
        json={"password": PASSWORD},
    )
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert all(part in cookie.lower() for part in ("httponly", "secure", "samesite=strict"))
    assert "no-store" in r.headers["cache-control"]
    # HTTP test runner does not use a TLS transport. Verify Secure attribute above,
    # then explicitly replay the cookie as a TLS-terminating proxy would.
    auth = {"Cookie": cookie.split(";", 1)[0], "X-Forwarded-For": "198.51.100.11"}
    assert client.get("/api/admin/menu", headers=auth).status_code == 200
    assert client.post("/api/admin/cloudinary/check", headers=auth).status_code == 503
    assert client.post("/api/admin/logout", headers=auth).status_code == 200
    assert client.get("/api/admin/menu", headers=auth).status_code == 401


def get_menu(i):
    with httpx.Client(base_url=BASE, timeout=15) as client:
        return client.get("/api/menu", headers={"X-Forwarded-For": f"192.0.2.{i + 1}"}).status_code


with ThreadPoolExecutor(max_workers=12) as executor:
    assert list(executor.map(get_menu, range(60))) == [200] * 60

print(
    "Production profile: restricted PostgreSQL role, security headers, cookies, proxy and 60 concurrent menu requests passed"
)
