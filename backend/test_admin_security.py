import time
import unittest
from unittest.mock import Mock
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.admin_security import AccessVerifier, AdminAccessMiddleware


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.verifier = AccessVerifier("https://example.cloudflareaccess.com", "aud-test", "owner@example.com")
        self.verifier.keys = Mock()
        self.verifier.keys.get_signing_key_from_jwt.return_value.key = self.key.public_key()
        app = FastAPI()
        app.add_middleware(AdminAccessMiddleware, verifier=self.verifier)
        @app.get("/")
        @app.get("/api/admin/menu")
        def route():
            return {"ok": True}
        self.client = TestClient(app)

    def token(self, **overrides):
        claims = {"iss": self.verifier.issuer, "aud": self.verifier.audience,
                  "exp": int(time.time()) + 600, "sub": "owner", "email": "owner@example.com"}
        claims.update(overrides)
        return jwt.encode(claims, self.key, algorithm="RS256")

    def get_admin(self, token=None, path="/api/admin/menu"):
        headers = {"Host": "admin.harmony-sweets.com"}
        if token:
            headers["Cf-Access-Jwt-Assertion"] = token
        return self.client.get(path, headers=headers)

    def test_public_site(self):
        self.assertEqual(self.client.get("/", headers={"Host": "harmony-sweets.com"}).status_code, 200)

    def test_public_admin_api_even_with_valid_token(self):
        self.assertEqual(self.client.get("/api/admin/menu", headers={"Host": "harmony-sweets.com",
                         "Cf-Access-Jwt-Assertion": self.token()}).status_code, 404)

    def test_admin_requires_access_for_page_and_api(self):
        self.assertEqual(self.get_admin(path="/").status_code, 403)
        self.assertEqual(self.get_admin().status_code, 403)

    def test_valid_jwt(self):
        result = self.get_admin(self.token())
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result.headers["cache-control"])

    def test_wrong_audience(self):
        self.assertEqual(self.get_admin(self.token(aud="wrong")).status_code, 403)

    def test_wrong_issuer(self):
        self.assertEqual(self.get_admin(self.token(iss="https://other.cloudflareaccess.com")).status_code, 403)

    def test_expired(self):
        self.assertEqual(self.get_admin(self.token(exp=int(time.time())-10)).status_code, 403)

    def test_wrong_email(self):
        self.assertEqual(self.get_admin(self.token(email="other@example.com")).status_code, 403)

    def test_config_missing_fails_closed(self):
        self.verifier.keys = None
        self.assertEqual(self.get_admin(self.token()).status_code, 503)

    def test_invalid_signature(self):
        rogue = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        claims = jwt.decode(self.token(), options={"verify_signature": False})
        self.assertEqual(self.get_admin(jwt.encode(claims, rogue, algorithm="RS256")).status_code, 403)


if __name__ == "__main__":
    unittest.main()
