import os, tempfile, unittest
from pathlib import Path
temp=tempfile.TemporaryDirectory()
os.environ["DATA_DIR"]=temp.name
os.environ["ADMIN_PASSWORD"]="test-only-password"
os.environ["COOKIE_SECURE"]="0"
from fastapi.testclient import TestClient
from backend.main import app

class MenuTests(unittest.TestCase):
    def test_menu_pdf_and_auth(self):
        with TestClient(app) as c:
            r=c.get("/api/menu")
            self.assertEqual(r.status_code,200)
            self.assertEqual(len(r.json()["products"]),48)
            self.assertEqual(c.get("/api/health").status_code,200)
            from backend.main import initialize
            initialize()
            self.assertEqual(len(c.get("/api/menu").json()["products"]),48)
            self.assertEqual(c.get("/api/admin/menu").status_code,403)
            headers={"X-Harmony-Admin":"1"}
            self.assertEqual(c.get("/api/admin/menu",headers=headers).status_code,401)
            self.assertEqual(c.post("/api/admin/login",headers=headers,json={"password":"test-only-password"}).status_code,200)
            self.assertEqual(c.get("/api/admin/menu",headers=headers).status_code,200)
            r=c.post("/api/orders/pdf",json={"items":[{"product_id":25,"variant":"Large","quantity":2}]})
            self.assertEqual(r.status_code,200,r.text)
            self.assertEqual(r.json()["total_cents"],16000)
            pdf=c.get(r.json()["pdf_path"])
            self.assertEqual(pdf.status_code,200)
            self.assertTrue(pdf.content.startswith(b"%PDF"))
            self.assertEqual(c.post("/api/orders/pdf",json={"items":[{"product_id":25,"variant":"wrong","quantity":2}]}).status_code,409)
            r=c.post("/api/admin/categories",headers=headers,json={"name":"Test","position":2})
            self.assertEqual(r.status_code,200)
            self.assertEqual(c.delete("/api/admin/categories/"+str(r.json()["id"]),headers=headers).status_code,200)
