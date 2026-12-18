"""Origin-side Cloudflare Access verification for the owner dashboard."""
import os
import re
import logging
import jwt
from jwt import PyJWKClient
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

ADMIN_HOST = "admin.harmony-sweets.com"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
LOGGER = logging.getLogger(__name__)


class AccessVerifier:
    def __init__(self, team, audience, allowed_emails):
        self.issuer = team.strip().rstrip("/")
        self.audience = audience.strip()
        self.emails = {email.strip().lower() for email in allowed_emails.split(",") if email.strip()}
        self.keys = None
        if re.fullmatch(r"https://[a-z0-9-]+\.cloudflareaccess\.com", self.issuer) and self.audience and self.emails:
            self.keys = PyJWKClient(self.issuer + "/cdn-cgi/access/certs", timeout=4)

    def verify(self, token):
        if self.keys is None:
            return 503, None
        if not token or len(token) > 16384:
            return 403, None
        try:
            if jwt.get_unverified_header(token).get("alg") != "RS256":
                return 403, None
            key = self.keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=self.audience,
                                issuer=self.issuer, options={"require": ["exp", "iss", "aud", "sub"]})
            email = claims.get("email")
            if not isinstance(email, str) or email.lower() not in self.emails:
                return 403, None
            return 200, email.lower()
        except (jwt.PyJWTError, ValueError, TypeError):
            return 403, None
        except Exception:
            LOGGER.warning("Cloudflare Access verification unavailable", exc_info=False)
            return 503, None


class AdminAccessMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, allow_local=False, verifier=None):
        super().__init__(app)
        self.allow_local = allow_local
        self.verifier = verifier or AccessVerifier(
            os.getenv("CF_ACCESS_TEAM_DOMAIN", ""),
            os.getenv("CF_ACCESS_AUD", ""),
            os.getenv("CF_ACCESS_EMAILS", ""),
        )

    async def dispatch(self, request, call_next):
        host = (request.url.hostname or "").lower()
        path = request.url.path
        admin_api = path == "/api/admin" or path.startswith("/api/admin/")
        if host == ADMIN_HOST:
            status, email = await run_in_threadpool(self.verifier.verify, request.headers.get("cf-access-jwt-assertion", ""))
            if status != 200:
                return JSONResponse({"detail": "Admin access unavailable" if status == 503 else "Forbidden"},
                                    status_code=status, headers={"Cache-Control": "no-store"})
            request.state.access_email = email
        elif admin_api and not (self.allow_local and host in LOCAL_HOSTS):
            return JSONResponse({"detail": "Not found"}, status_code=404, headers={"Cache-Control": "no-store"})

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if host == ADMIN_HOST or admin_api:
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response
