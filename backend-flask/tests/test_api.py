import os
import tempfile
import unittest

TEMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(TEMP_DIR.name, "test.db")
os.environ["ARTEM_API_KEY"] = "test-api-key"
os.environ.pop("ADMIN_EMAIL", None)
os.environ.pop("ADMIN_PASSWORD", None)

from app import app, get_db, hash_password


class ArtemClavaApiTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_home_and_about(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/about").json["backend"], "Flask")

    def test_register_login_me_logout(self):
        response = self.client.post("/auth/register", json={
            "name": "Test User", "email": "test@example.com", "password": "password123"
        })
        self.assertEqual(response.status_code, 201)
        login = self.client.post("/auth/login", json={
            "email": "test@example.com", "password": "password123"
        })
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.get("/auth/me").status_code, 200)
        self.assertEqual(self.client.post("/auth/logout").status_code, 200)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_create_and_view_customer_enquiry(self):
        self.client.post("/auth/register", json={
            "name": "Enquiry User", "email": "enquiry@example.com", "password": "password123"
        })
        self.client.post("/auth/login", json={
            "email": "enquiry@example.com", "password": "password123"
        })
        created = self.client.post("/enquiries", json={
            "name": "Enquiry User", "email": "enquiry@example.com",
            "service": "Interior Design", "message": "Please contact me about this service."
        })
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.get("/auth/my-enquiries").json["total"], 1)

    def test_legacy_api_key_protection(self):
        self.assertEqual(self.client.get("/enquiries").status_code, 401)
        self.assertEqual(self.client.get(
            "/enquiries", headers={"X-API-Key": "test-api-key"}
        ).status_code, 200)

    def test_validation_rejects_bad_registration(self):
        response = self.client.post("/auth/register", json={
            "name": "A", "email": "not-an-email", "password": "123"
        })
        self.assertEqual(response.status_code, 400)


    def test_admin_enquiry_management(self):
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT OR IGNORE INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                ("Admin", "admin-test@example.com", hash_password("admin-password-123"), "admin"),
            )
            db.commit()

        login = self.client.post("/auth/login", json={
            "email": "admin-test@example.com", "password": "admin-password-123"
        })
        self.assertEqual(login.status_code, 200)

        created = self.client.post("/enquiries", json={
            "name": "Admin Test", "email": "admin-test@example.com",
            "service": "Consultation", "message": "Please contact me about this test."
        })
        self.assertEqual(created.status_code, 201)
        enquiry_id = created.json["enquiry"]["id"]

        self.assertEqual(self.client.get("/admin/enquiries").status_code, 200)
        updated = self.client.put(f"/admin/enquiries/{enquiry_id}", json={"service": "Updated Service"})
        self.assertEqual(updated.status_code, 200)
        deleted = self.client.delete(f"/admin/enquiries/{enquiry_id}")
        self.assertEqual(deleted.status_code, 200)

if __name__ == "__main__":
    unittest.main()
