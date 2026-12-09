import os, tempfile, unittest, io
from urllib.parse import urlsplit

# Tests must never point to a real hosted database or Cloudinary account.
if os.environ.get("DATABASE_URL"):
    test_db = urlsplit(os.environ["DATABASE_URL"])
    if test_db.hostname not in ("127.0.0.1", "localhost", "::1") or test_db.path != "/harmony_test":
        raise RuntimeError("Tests require an isolated local harmony_test database")
os.environ.pop("CLOUDINARY_URL", None)
os.environ.pop("RENDER", None)
from unittest.mock import patch
from PIL import Image

temp = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = temp.name
os.environ["ADMIN_PASSWORD"] = "test-only-password"
os.environ["COOKIE_SECURE"] = "0"
from fastapi.testclient import TestClient
from backend.main import app


class MenuTests(unittest.TestCase):
    def test_menu_pdf_and_auth(self):
        with TestClient(app) as c:
            r = c.get("/api/menu")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(len(r.json()["products"]), 48)
            self.assertEqual(c.get("/api/health").status_code, 200)
            from backend.main import initialize

            initialize()
            self.assertEqual(len(c.get("/api/menu").json()["products"]), 48)
            self.assertEqual(c.get("/api/admin/menu").status_code, 403)
            headers = {"X-Harmony-Admin": "1"}
            self.assertEqual(c.get("/api/admin/menu", headers=headers).status_code, 401)
            self.assertEqual(
                c.post(
                    "/api/admin/login", headers=headers, json={"password": "test-only-password"}
                ).status_code,
                200,
            )
            self.assertEqual(c.get("/api/admin/menu", headers=headers).status_code, 200)
            r = c.post(
                "/api/orders/pdf",
                json={"items": [{"product_id": 25, "variant": "Large", "quantity": 2}]},
            )
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["total_cents"], 16000)
            pdf = c.get(r.json()["pdf_path"])
            self.assertEqual(pdf.status_code, 200)
            self.assertTrue(pdf.content.startswith(b"%PDF"))
            self.assertEqual(
                c.post(
                    "/api/orders/pdf",
                    json={"items": [{"product_id": 25, "variant": "wrong", "quantity": 2}]},
                ).status_code,
                409,
            )
            r = c.post(
                "/api/admin/categories", headers=headers, json={"name": "Test", "position": 2}
            )
            self.assertEqual(r.status_code, 200)
            self.assertEqual(
                c.delete(
                    "/api/admin/categories/" + str(r.json()["id"]), headers=headers
                ).status_code,
                200,
            )

    def test_cloudinary_upload_and_migration(self):
        from backend.main import db

        with TestClient(app) as c:
            headers = {"X-Harmony-Admin": "1"}
            c.post("/api/admin/login", headers=headers, json={"password": "test-only-password"})
            buf = io.BytesIO()
            Image.new("RGB", (20, 20), "red").save(buf, "PNG")
            with patch("backend.main.cloud_ready", return_value=False):
                self.assertEqual(
                    c.post(
                        "/api/admin/upload",
                        headers=headers,
                        files={"file": ("test.png", buf.getvalue(), "image/png")},
                    ).status_code,
                    503,
                )
            with (
                patch("backend.main.cloud_ready", return_value=True),
                patch(
                    "backend.main.cloudinary.uploader.upload",
                    return_value={
                        "public_id": "harmony-sweets/test",
                        "secure_url": "https://res.cloudinary.com/test/image/upload/test.webp",
                    },
                ),
            ):
                result = c.post(
                    "/api/admin/upload",
                    headers=headers,
                    files={"file": ("test.png", buf.getvalue(), "image/png")},
                )
                self.assertEqual(result.status_code, 200, result.text)
                path = result.json()["image"]
                self.assertEqual(c.get(path, follow_redirects=False).status_code, 307)
                self.assertEqual(
                    c.get(path, follow_redirects=False).headers["location"], result.json()["url"]
                )
                with db() as con:
                    con.execute(
                        "INSERT INTO media(path,content) VALUES(?,?) ON CONFLICT(path) DO NOTHING",
                        ("/assets/legacy-test.webp", buf.getvalue()),
                    )
                migrated = c.post("/api/admin/migrate-images", headers=headers)
                self.assertEqual(migrated.status_code, 200, migrated.text)
                self.assertEqual(
                    c.get("/assets/legacy-test.webp", follow_redirects=False).status_code, 307
                )
                with db() as con:
                    self.assertIsNotNone(
                        con.execute(
                            "SELECT content FROM media WHERE path=?", ("/assets/legacy-test.webp",)
                        ).fetchone()
                    )

    def test_cloudinary_url_normalization(self):
        from backend.cloud_config import normalize_cloudinary_url

        url = "cloudinary://123456:test-secret@example-cloud"
        self.assertEqual(normalize_cloudinary_url(url), url)
        self.assertEqual(normalize_cloudinary_url('CLOUDINARY_URL="' + url + '"'), url)
        self.assertEqual(normalize_cloudinary_url("  '" + url + "'  "), url)
        self.assertEqual(normalize_cloudinary_url("https://res.cloudinary.com/test"), "")
        self.assertEqual(normalize_cloudinary_url("cloudinary://API_KEY:API_SECRET@CLOUD_NAME"), "")
        self.assertEqual(normalize_cloudinary_url("cloudinary://test"), "")

    def test_invalid_cloudinary_configuration_does_not_crash_import(self):
        import subprocess, sys

        env = dict(os.environ, CLOUDINARY_URL="https://not-a-cloudinary-connection")
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from backend.main import app, cloud_ready; assert not cloud_ready()",
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_security_limits(self):
        from backend.security import LocalLimiter, client_key

        limit = LocalLimiter(maximum=2)
        self.assertEqual(limit.check(("pdf", "a"), 2, 60), 0)
        self.assertEqual(limit.check(("pdf", "a"), 2, 60), 0)
        self.assertGreater(limit.check(("pdf", "a"), 2, 60), 0)
        self.assertEqual(
            client_key({"client": ("127.0.0.1", 1), "headers": [(b"x-forwarded-for", b"8.8.8.8")]}),
            "127.0.0.1",
        )
        with TestClient(app) as c:
            r = c.get("/api/menu")
            self.assertEqual(r.headers["x-content-type-options"], "nosniff")
            self.assertEqual(c.post("/api/orders/pdf", content=b"x" * 131073).status_code, 413)
            self.assertEqual(
                c.post(
                    "/api/admin/products", headers={"X-Harmony-Admin": "1"}, json={}
                ).status_code,
                401,
            )

    def test_z_login_rate_limit(self):
        from backend.main import db, initialize

        initialize()
        with db() as con:
            con.execute("DELETE FROM login_attempts")
        with TestClient(app) as c:
            headers = {"X-Harmony-Admin": "1"}
            for _ in range(5):
                self.assertEqual(
                    c.post(
                        "/api/admin/login", headers=headers, json={"password": "wrong"}
                    ).status_code,
                    401,
                )
            r = c.post("/api/admin/login", headers=headers, json={"password": "wrong"})
            self.assertEqual(r.status_code, 429)
            self.assertIn("retry-after", r.headers)
        with db() as con:
            con.execute("DELETE FROM login_attempts")

    def test_pillow_webp_and_pdf_logo(self):
        from backend.main import db

        buf = io.BytesIO()
        Image.new("RGB", (48, 32), "white").save(buf, "WEBP")
        with TestClient(app) as c:
            with db() as con:
                old = con.execute(
                    "SELECT content FROM media WHERE path=?", ("/assets/logo.webp",)
                ).fetchone()
                con.execute(
                    "INSERT INTO media(path,content) VALUES(?,?) ON CONFLICT(path) DO UPDATE SET content=excluded.content",
                    ("/assets/logo.webp", buf.getvalue()),
                )
            try:
                result = c.post(
                    "/api/orders/pdf",
                    json={"items": [{"product_id": 25, "variant": "Large", "quantity": 1}]},
                )
                self.assertEqual(result.status_code, 200, result.text)
                self.assertTrue(c.get(result.json()["pdf_path"]).content.startswith(b"%PDF"))
            finally:
                with db() as con:
                    if old:
                        con.execute(
                            "UPDATE media SET content=? WHERE path=?",
                            (old["content"], "/assets/logo.webp"),
                        )
                    else:
                        con.execute("DELETE FROM media WHERE path=?", ("/assets/logo.webp",))

    def test_shared_image_processing(self):
        from backend.images import normalize_image

        buf = io.BytesIO()
        Image.new("RGB", (1300, 650), "blue").save(buf, "PNG")
        with Image.open(io.BytesIO(normalize_image(buf.getvalue()))) as image:
            self.assertEqual(image.format, "WEBP")
            self.assertEqual(image.size, (1200, 600))
        with self.assertRaises(ValueError):
            normalize_image(b"not an image")

    def test_batch_quote_preserves_order_and_prices(self):
        from backend.main import Basket, quote, initialize

        initialize()
        rows, total = quote(
            Basket(
                items=[
                    {"product_id": 25, "variant": "Large", "quantity": 2},
                    {"product_id": 25, "variant": "Large", "quantity": 1},
                ]
            )
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(total, 24000)
        self.assertEqual([r["quantity"] for r in rows], [2, 1])

    def test_public_menu_uses_cdn_but_admin_keeps_image_alias(self):
        from backend.main import db

        path = "/assets/sweet-01.webp"
        url = "https://res.cloudinary.com/test/image/upload/example.webp"
        with TestClient(app) as c:
            with db() as con:
                old = con.execute(
                    "SELECT public_id,url FROM cloud_media WHERE path=?", (path,)
                ).fetchone()
                con.execute(
                    "INSERT INTO cloud_media(path,public_id,url) VALUES(?,?,?) ON CONFLICT(path) DO UPDATE SET public_id=excluded.public_id,url=excluded.url",
                    (path, "test", url),
                )
            try:
                self.assertEqual(c.get("/api/menu").json()["products"][0]["image"], url)
                headers = {"X-Harmony-Admin": "1"}
                c.post("/api/admin/login", headers=headers, json={"password": "test-only-password"})
                self.assertEqual(
                    c.get("/api/admin/menu", headers=headers).json()["products"][0]["image"], path
                )
            finally:
                with db() as con:
                    if old:
                        con.execute(
                            "UPDATE cloud_media SET public_id=?,url=? WHERE path=?",
                            (old["public_id"], old["url"], path),
                        )
                    else:
                        con.execute("DELETE FROM cloud_media WHERE path=?", (path,))

    def test_persistent_session_and_pdf_limit(self):
        from backend.main import db, initialize, persistent_pdf_limit
        from fastapi import HTTPException

        initialize()
        headers = {"X-Harmony-Admin": "1"}
        with TestClient(app) as c:
            self.assertEqual(
                c.post(
                    "/api/admin/login", headers=headers, json={"password": "test-only-password"}
                ).status_code,
                200,
            )
            token = c.cookies.get("harmony_session")
        with TestClient(app) as c:
            c.cookies.set("harmony_session", token)
            self.assertEqual(c.get("/api/admin/menu", headers=headers).status_code, 200)
            self.assertEqual(c.post("/api/admin/logout", headers=headers).status_code, 200)
            self.assertEqual(c.get("/api/admin/menu", headers=headers).status_code, 401)
        try:
            for _ in range(5):
                persistent_pdf_limit("test-persistence")
            with self.assertRaises(HTTPException) as ctx:
                persistent_pdf_limit("test-persistence")
            self.assertEqual(ctx.exception.status_code, 429)
        finally:
            with db() as con:
                con.execute("DELETE FROM pdf_limits WHERE client_key=?", ("test-persistence",))

    def test_proxy_isolation_and_ipv6_rotation(self):
        from backend.security import client_key
        from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
        from fastapi import FastAPI, Request

        fake = FastAPI()

        @fake.get("/")
        def address(request: Request):
            return {"key": client_key(request.scope)}

        wrapped = ProxyHeadersMiddleware(fake, trusted_hosts="10.0.0.1")
        with TestClient(wrapped, client=("10.0.0.1", 1000)) as c:
            r = c.get("/", headers={"X-Forwarded-For": "203.0.113.99, 198.51.100.10"})
            self.assertEqual(r.json()["key"], "198.51.100.10")
        with TestClient(wrapped, client=("198.51.100.11", 1000)) as c:
            self.assertEqual(
                c.get("/", headers={"X-Forwarded-For": "203.0.113.99"}).json()["key"],
                "198.51.100.11",
            )
        self.assertEqual(
            client_key({"client": ("2001:db8:1:2::1", 1)}),
            client_key({"client": ("2001:db8:1:2::2", 1)}),
        )

    def test_parallel_pdf_limit_and_distinct_clients(self):
        from backend.main import db, initialize, persistent_pdf_limit
        from concurrent.futures import ThreadPoolExecutor
        from fastapi import HTTPException

        initialize()
        keys = ("parallel-test-a", "parallel-test-b")

        def attempt(key):
            try:
                persistent_pdf_limit(key)
                return 200
            except HTTPException as e:
                return e.status_code

        try:
            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(attempt, [keys[0]] * 10 + [keys[1]] * 3))
            self.assertEqual(results[:10].count(200), 5)
            self.assertEqual(results[:10].count(429), 5)
            self.assertEqual(results[10:], [200] * 3)
        finally:
            with db() as con:
                for key in keys:
                    con.execute("DELETE FROM pdf_limits WHERE client_key=?", (key,))

    def test_request_guard_parallel_capacity(self):
        import asyncio
        from backend.security import RequestGuard

        async def scenario():
            gate = asyncio.Event()
            entered = 0

            async def inner(scope, receive, send):
                nonlocal entered
                entered += 1
                await gate.wait()
                await send({"type": "http.response.start", "status": 200, "headers": []})
                await send({"type": "http.response.body", "body": b"ok"})

            guard = RequestGuard(inner)

            async def call(i):
                statuses = []

                async def receive():
                    return {"type": "http.request", "body": b"", "more_body": False}

                async def send(message):
                    if message["type"] == "http.response.start":
                        statuses.append(message["status"])

                await guard(
                    {
                        "type": "http",
                        "method": "POST",
                        "path": "/api/orders/pdf",
                        "client": ("192.0.2." + str(i), 1),
                        "headers": [],
                    },
                    receive,
                    send,
                )
                return statuses[0]

            tasks = [asyncio.create_task(call(i)) for i in range(1, 4)]
            for _ in range(30):
                if entered == 3:
                    break
                await asyncio.sleep(0.01)
            self.assertEqual(entered, 3)
            try:
                self.assertEqual(await call(4), 429)
            finally:
                gate.set()
            self.assertEqual(await asyncio.gather(*tasks), [200, 200, 200])
            self.assertEqual(await call(5), 200)

        asyncio.run(scenario())

    def test_menu_cache_invalidation(self):
        from backend.main import load_menu

        with TestClient(app) as c:
            headers = {"X-Harmony-Admin": "1"}
            c.post("/api/admin/login", headers=headers, json={"password": "test-only-password"})
            with patch("backend.main.load_menu", wraps=load_menu) as load:
                self.assertEqual(c.get("/api/menu").status_code, 200)
                self.assertEqual(c.get("/api/menu").status_code, 200)
                self.assertEqual(load.call_count, 1)
                result = c.post(
                    "/api/admin/categories",
                    headers=headers,
                    json={"name": "Cache test", "position": 998},
                )
                self.assertEqual(result.status_code, 200)
                category = result.json()["id"]
                try:
                    self.assertTrue(
                        any(x["id"] == category for x in c.get("/api/menu").json()["categories"])
                    )
                    self.assertEqual(load.call_count, 2)
                finally:
                    c.delete("/api/admin/categories/" + str(category), headers=headers)
                self.assertFalse(
                    any(x["id"] == category for x in c.get("/api/menu").json()["categories"])
                )
                self.assertEqual(load.call_count, 3)

    def test_expiry_cleanup(self):
        from backend.main import db, cleanup_expired, initialize
        import time

        initialize()
        token = "expired-test-token"
        with db() as con:
            con.execute(
                "INSERT INTO order_pdfs(token,content,expires_at) VALUES(?,?,?) ON CONFLICT(token) DO NOTHING",
                (token, b"test", int(time.time()) - 1),
            )
        cleanup_expired()
        with db() as con:
            self.assertIsNone(
                con.execute("SELECT token FROM order_pdfs WHERE token=?", (token,)).fetchone()
            )

    def test_postgres_pool_lifespan(self):
        import backend.main as main

        with TestClient(app) as c:
            if main.DATABASE_URL:
                self.assertIsNotNone(main.pool)
                self.assertLessEqual(main.pool.max_size, 4)
            self.assertEqual(c.get("/api/health").status_code, 200)
        self.assertIsNone(main.pool)

    def test_staged_zip_owner_and_batches(self):
        import zipfile

        buf = io.BytesIO()
        Image.new("RGB", (20, 20), "red").save(buf, "WEBP")
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            for name in ["assets/logo.webp"] + [
                f"assets/{prefix}-{i:02}.webp" for prefix in ("food", "sweet") for i in range(1, 25)
            ]:
                z.writestr(name, buf.getvalue())
        headers = {"X-Harmony-Admin": "1"}
        with TestClient(app) as c:
            c.post("/api/admin/login", headers=headers, json={"password": "test-only-password"})
            with (
                patch("backend.main.cloud_ready", return_value=True),
                patch(
                    "backend.main.upload_cloud",
                    side_effect=lambda path, content: (
                        path,
                        "test",
                        "https://res.cloudinary.com/test/image/upload/example.webp",
                    ),
                ),
                patch("backend.main.persist_cloud") as persist,
            ):
                stage = c.post(
                    "/api/admin/import-assets/stage",
                    headers=headers,
                    files={"file": ("assets.zip", archive.getvalue(), "application/zip")},
                )
                self.assertEqual(stage.status_code, 200, stage.text)
                token = stage.json()["token"]
                first = c.post(
                    "/api/admin/import-assets/batch",
                    headers=headers,
                    json={"token": token, "offset": 0},
                )
                self.assertEqual(first.json(), {"imported": 4, "next_offset": 4})
                self.assertEqual(persist.call_count, 4)
                from backend.main import import_stages

                self.assertIsNone(import_stages.get("different-owner", token))
                last = c.post(
                    "/api/admin/import-assets/batch",
                    headers=headers,
                    json={"token": token, "offset": 48},
                )
                self.assertEqual(last.json(), {"imported": 1, "next_offset": None})
                self.assertEqual(
                    c.post(
                        "/api/admin/import-assets/batch",
                        headers=headers,
                        json={"token": token, "offset": 0},
                    ).status_code,
                    404,
                )

    def test_cloudinary_connection_check(self):
        headers = {"X-Harmony-Admin": "1"}
        with TestClient(app) as c:
            self.assertEqual(
                c.post("/api/admin/cloudinary/check", headers=headers).status_code, 401
            )
            c.post("/api/admin/login", headers=headers, json={"password": "test-only-password"})
            with patch("backend.main.cloud_ready", return_value=True):
                with patch("backend.main.cloudinary.api.ping", return_value={"status": "ok"}):
                    result = c.post("/api/admin/cloudinary/check", headers=headers)
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.json(), {"connected": True})
                with patch("backend.main.cloudinary.api.ping", side_effect=RuntimeError("test")):
                    result = c.post("/api/admin/cloudinary/check", headers=headers)
                    self.assertEqual(result.status_code, 502)
                    self.assertNotIn("RuntimeError", result.text)


    def test_validation_does_not_echo_password_or_token(self):
        headers = {"X-Harmony-Admin": "1"}
        with TestClient(app) as c:
            value = "sensitive-test-value" * 40
            response = c.post("/api/admin/login", headers=headers, json={"password": value})
            self.assertEqual(response.status_code, 422)
            self.assertNotIn(value, response.text)
            self.assertEqual(response.json(), {"detail": "Invalid request data"})

    def test_trailing_slash_rate_limit_classification(self):
        from backend.security import bucket_for

        for method, path, bucket in (
            ("POST", "/api/admin/login/", "login"),
            ("POST", "/api/orders/pdf/", "pdf"),
            ("POST", "/api/admin/import-assets/stage/", "import"),
            ("GET", "/api/menu/", "menu"),
        ):
            self.assertEqual(bucket_for(method, path), bucket)

    def test_category_product_write_race(self):
        from concurrent.futures import ThreadPoolExecutor
        from fastapi import HTTPException
        from backend.main import (
            Category,
            Product,
            Variant,
            save,
            delete_category,
            delete_product,
            initialize,
        )

        initialize()
        category = save("categories", Category(name="Race test"))
        product = Product(
            category_id=category["id"],
            name="Race test",
            variants=[Variant(name="One", price_cents=1)],
        )

        def add():
            try:
                return save("products", product)
            except HTTPException as e:
                return e.status_code

        def remove():
            try:
                return delete_category(category["id"])
            except HTTPException as e:
                return e.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            a = executor.submit(add)
            b = executor.submit(remove)
            created, deleted = a.result(), b.result()
        if isinstance(created, dict):
            self.assertEqual(deleted, 409)
            delete_product(created["id"])
            delete_category(category["id"])
        else:
            self.assertEqual(created, 404)
            self.assertEqual(deleted, {"ok": True})
