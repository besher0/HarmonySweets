import os, time, threading, ipaddress, asyncio, logging, json
from uuid import uuid4
from collections import OrderedDict
from starlette.responses import JSONResponse

# Per-process guard: bounded memory, no database writes on public reads.
# Render deployment is single worker. Revisit before horizontal scaling.
RULES = {
    "menu": (120, 60),
    "pdf": (5, 60),
    "pdf_read": (30, 60),
    "upload": (10, 60),
    "import": (20, 300),
    "write": (60, 60),
    "media": (180, 60),
    "login": (30, 60),
    "admin_read": (120, 60),
    "cloud_check": (5, 60),
}


def bucket_for(method, path):
    path = path.rstrip("/") or "/"
    if path == "/api/menu":
        return "menu"
    if path == "/api/admin/login":
        return "login"
    if path == "/api/orders/pdf":
        return "pdf"
    if path.startswith("/api/orders/pdf/"):
        return "pdf_read"
    if path.startswith(("/assets/", "/uploads/")):
        return "media"
    if path == "/api/admin/upload":
        return "upload"
    if path == "/api/admin/cloudinary/check":
        return "cloud_check"
    if (
        path == "/api/admin/migrate-images"
        or path == "/api/admin/import-assets"
        or path.startswith("/api/admin/import-assets/")
    ):
        return "import"
    if path.startswith("/api/admin/") and method in ("POST", "PUT", "DELETE", "PATCH"):
        return "write"
    if path.startswith("/api/admin/"):
        return "admin_read"
    return None


class LocalLimiter:
    def __init__(self, maximum=10000):
        self.items = OrderedDict()
        self.lock = threading.Lock()
        self.maximum = maximum

    def check(self, key, limit, seconds):
        now = time.monotonic()
        with self.lock:
            count, expiry = self.items.get(key, (0, now + seconds))
            if expiry <= now:
                count, expiry = 0, now + seconds
            if count >= limit:
                return max(1, int(expiry - now) + 1)
            if key not in self.items and len(self.items) >= self.maximum:
                for k, (_, end) in list(self.items.items()):
                    if end <= now:
                        self.items.pop(k, None)
                if len(self.items) >= self.maximum:
                    return 1
            self.items[key] = (count + 1, expiry)
            return 0


def client_key(scope):
    # Uvicorn resolves forwarded addresses only for configured trusted peers.
    # Do not parse attacker-supplied forwarding headers in the app.
    host = (scope.get("client") or ("unknown", 0))[0]
    try:
        ip = ipaddress.ip_address(host)
        if isinstance(ip, ipaddress.IPv6Address):
            if ip.ipv4_mapped:
                return str(ip.ipv4_mapped)
            return str(ipaddress.ip_network((ip, 64), strict=False).network_address) + "/64"
        return str(ip)
    except ValueError:
        return "unknown"


class RequestGuard:
    def __init__(self, app):
        self.app = app
        self.limiter = LocalLimiter()
        self.lock = threading.Lock()
        self.inflight = 0
        self.total_inflight = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path, method = scope["path"].rstrip("/") or "/", scope["method"]
        request_id = uuid4().hex
        started = time.monotonic()
        bucket = bucket_for(method, path)
        logged = False

        def log_request(status):
            nonlocal logged
            if logged or not bucket:
                return
            if status >= 400 or os.getenv("LOG_REQUEST_TIMINGS") == "1":
                logging.getLogger("uvicorn.error").info(
                    json.dumps(
                        {
                            "event": "request",
                            "request_id": request_id,
                            "route_group": bucket,
                            "status": status,
                            "duration_ms": round((time.monotonic() - started) * 1000, 1),
                        }
                    )
                )
                logged = True

        async def secured_send(message):
            if message["type"] == "http.response.start":
                log_request(message["status"])
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode()))
                headers += [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ]
                if os.getenv("RENDER") == "true":
                    headers += [
                        (b"strict-transport-security", b"max-age=31536000"),
                        (
                            b"content-security-policy",
                            b"default-src 'self'; img-src 'self' https://res.cloudinary.com data:; style-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
                        ),
                    ]
                if path.startswith("/api/admin/") or path.startswith("/api/orders/"):
                    headers = [(k, v) for k, v in headers if k.lower() != b"cache-control"] + [
                        (b"cache-control", b"private, no-store")
                    ]
                message = dict(message, headers=headers)
            await send(message)

        async def reject(status, detail, retry=None):
            headers = {"Retry-After": str(retry)} if retry else {}
            await JSONResponse({"detail": detail}, status_code=status, headers=headers)(
                scope, receive, secured_send
            )

        if bucket:
            limit, seconds = RULES[bucket]
            retry = self.limiter.check((bucket, client_key(scope)), limit, seconds)
            if retry:
                return await reject(429, "Too many requests. Try again later.", retry)
        # A separate global budget prevents distributed abuse of expensive endpoints.
        if bucket in ("login", "pdf"):
            limit = 60 if bucket == "login" else 30
            retry = self.limiter.check((bucket, "global"), limit, 60)
            if retry:
                return await reject(429, "Service temporarily busy. Try again later.", retry)
        expensive = bucket in ("pdf", "upload", "import", "cloud_check")
        with self.lock:
            capacity = 34 if path == "/api/health" else 32
            allowed = self.total_inflight < capacity and (not expensive or self.inflight < 3)
            if allowed:
                self.total_inflight += 1
                if expensive:
                    self.inflight += 1
        if not allowed:
            return await reject(429, "Server busy. Try again shortly.", 5)
        try:
            # Bound entire body before FastAPI parses multipart or JSON. Read only on write routes.
            if method in ("POST", "PUT", "PATCH", "DELETE"):
                maximum = (
                    13 * 1024 * 1024
                    if path in ("/api/admin/import-assets", "/api/admin/import-assets/stage")
                    else 9 * 1024 * 1024
                    if path == "/api/admin/upload"
                    else 128 * 1024
                )
                headers = dict(scope.get("headers", []))
                try:
                    if int(headers.get(b"content-length", b"0")) > maximum:
                        return await reject(413, "Request too large")
                except ValueError:
                    return await reject(400, "Invalid Content-Length")
                chunks = bytearray()
                deadline = time.monotonic() + 30
                while True:
                    try:
                        message = await asyncio.wait_for(
                            receive(), timeout=max(0.001, min(15, deadline - time.monotonic()))
                        )
                    except asyncio.TimeoutError:
                        return await reject(408, "Request body timed out")
                    if message["type"] == "http.disconnect":
                        return
                    if time.monotonic() > deadline:
                        return await reject(408, "Request body timed out")
                    body = message.get("body", b"")
                    if len(chunks) + len(body) > maximum:
                        return await reject(413, "Request too large")
                    chunks.extend(body)
                    if not message.get("more_body", False):
                        break
                original_receive = receive
                pending = True

                async def replay():
                    nonlocal pending
                    if pending:
                        pending = False
                        return {
                            "type": "http.request",
                            "body": bytes(chunks),
                            "more_body": False,
                        }
                    return await original_receive()

                receive = replay

            await self.app(scope, receive, secured_send)
        except Exception:
            log_request(500)
            raise
        finally:
            with self.lock:
                self.total_inflight -= 1
                if expensive:
                    self.inflight -= 1
