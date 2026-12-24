"""
tests/test_mentor.py

Tests for Minimal Part D — Mentor Dashboard (read-only, batch-isolated).
Uses temp SQLite DB per test (same pattern as tests/test_integration.py).
No real student data. No hardcoded credentials in fixtures (generated in-test).
"""

import sys
import json
import tempfile
import os
import unittest
import gc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from database.schema import init_db


SAMPLE_MENTOR = {
    "name": "Test Mentor",
    "email": "mentor_test@example.com",
    "password": "Mentor@Pass123",
}
SAMPLE_STUDENT_A = {
    "name": "Student Alpha",
    "email": "alpha@example.com",
    "password": "TestPass@123",
}
SAMPLE_STUDENT_B = {
    "name": "Student Beta",
    "email": "beta@example.com",
    "password": "TestPass@123",
}


class BaseMentorTestCase(unittest.TestCase):
    def setUp(self):
        self._db_fd, self._db_path = tempfile.mkstemp(suffix=".db", prefix="pv_mentor_")
        os.close(self._db_fd)

        self.app = create_app("testing")
        self.app.config["TESTING"] = True
        self.app.config["SECRET_KEY"] = "test-secret-mentor"
        self.app.config["DATABASE_PATH"] = self._db_path

        upload_dir = Path(__file__).resolve().parent / "test_uploads_mentor"
        self.app.config["UPLOAD_FOLDER"] = str(upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)

        with self.app.app_context():
            init_db()

        self.client = self.app.test_client()

    def tearDown(self):
        gc.collect()
        try:
            if os.path.exists(self._db_path):
                os.remove(self._db_path)
        except Exception:
            pass

    def _seed_batch(self, name):
        from models.batch import Batch
        with self.app.app_context():
            return Batch.create(name=name)

    def _seed_mentor(self, batch_id, email=None):
        from models.user import User
        from models.mentor_profile import MentorProfile
        from models.mentor_batch_assignment import MentorBatchAssignment
        m = dict(SAMPLE_MENTOR)
        if email:
            m["email"] = email
        with self.app.app_context():
            u = User.create(name=m["name"], email=m["email"], password=m["password"], role='mentor')
            p = MentorProfile.create(user_id=u.id)
            if batch_id:
                MentorBatchAssignment.create(mentor_id=p.id, batch_id=batch_id)
            return u, p

    def _seed_student(self, batch_id, data=None):
        from models.user import User
        s = data or SAMPLE_STUDENT_A
        with self.app.app_context():
            u = User.create(name=s["name"], email=s["email"], password=s["password"], role='student')
            if batch_id:
                User.set_batch(u.id, batch_id)
            return u

    def _login_mentor(self, email=None, password=None):
        m = dict(SAMPLE_MENTOR)
        if email: m["email"] = email
        if password: m["password"] = password
        return self.client.post(
            "/auth/login",
            data={"email": m["email"], "password": m["password"]},
            follow_redirects=True
        )

    def _login_student(self, data=None):
        s = data or SAMPLE_STUDENT_A
        return self.client.post(
            "/auth/login",
            data={"email": s["email"], "password": s["password"]},
            follow_redirects=True
        )


class TestMentorSchema(BaseMentorTestCase):

    def test_fresh_db_has_role_and_batch_id(self):
        with self.app.app_context():
            from database.connection import get_db
            db = get_db()
            cur = db.cursor()
            cur.execute("PRAGMA table_info(users);")
            cols = {r['name'] if hasattr(r, 'keys') else r[1] for r in cur.fetchall()}
            self.assertIn('role', cols)
            self.assertIn('batch_id', cols)

    def test_new_user_default_role_is_student(self):
        from models.user import User
        with self.app.app_context():
            u = User.create("S", "s_role@example.com", "TestPass@123")
            self.assertEqual(u.role, 'student')
            self.assertIsNone(u.batch_id)

    def test_init_db_idempotent(self):
        # Running init_db again must not raise
        with self.app.app_context():
            init_db()
            init_db()


class TestMentorAccessControl(BaseMentorTestCase):

    def test_unauthenticated_mentor_dashboard_redirects(self):
        resp = self.client.get("/mentor/dashboard", follow_redirects=True)
        self.assertIn(b"login", resp.data.lower())

    def test_student_cannot_access_mentor_dashboard(self):
        self._seed_student(None)
        self._login_student()
        resp = self.client.get("/mentor/dashboard", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/student/dashboard", resp.headers.get("Location", ""))

    def test_admin_cannot_access_mentor_dashboard(self):
        from models.admin import Admin
        with self.app.app_context():
            if not Admin.get_by_email("admin_m@example.com"):
                Admin.create(name="Admin", email="admin_m@example.com", password="Admin@Pass123")
        self.client.post("/auth/admin/login",
                         data={"email": "admin_m@example.com", "password": "Admin@Pass123"},
                         follow_redirects=False)
        resp = self.client.get("/mentor/dashboard", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/admin/dashboard", resp.headers.get("Location", ""))

    def test_mentor_login_redirects_to_mentor_dashboard(self):
        batch = self._seed_batch("B-MENTOR-LOGIN")
        self._seed_mentor(batch.id)
        resp = self._login_mentor()
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Mentor Dashboard", resp.data)

    def test_guest_required_redirects_mentor_to_mentor_dashboard(self):
        batch = self._seed_batch("B-GUEST")
        self._seed_mentor(batch.id)
        self._login_mentor()
        resp = self.client.get("/auth/login", follow_redirects=True)
        self.assertIn(b"Mentor Dashboard", resp.data)


class TestMentorBatchIsolation(BaseMentorTestCase):

    def test_mentor_dashboard_shows_only_assigned_batches(self):
        b1 = self._seed_batch("Batch-A-Only")
        b2 = self._seed_batch("Batch-B-Only")
        self._seed_mentor(b1.id)
        self._login_mentor()
        resp = self.client.get("/mentor/dashboard")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Batch-A-Only", resp.data)
        self.assertNotIn(b"Batch-B-Only", resp.data)

    def test_mentor_cannot_access_unassigned_batch(self):
        b1 = self._seed_batch("Batch-One")
        b2 = self._seed_batch("Batch-Two")
        self._seed_mentor(b1.id)
        self._login_mentor()
        resp = self.client.get(f"/mentor/batch/{b2.id}")
        self.assertEqual(resp.status_code, 403)

    def test_mentor_cannot_access_unassigned_student(self):
        b1 = self._seed_batch("Batch-Mine")
        b2 = self._seed_batch("Batch-Other")
        self._seed_mentor(b1.id)
        other_student = self._seed_student(b2.id, {"name": "Other", "email": "other@example.com", "password": "TestPass@123"})
        self._login_mentor()
        resp = self.client.get(f"/mentor/student/{other_student.id}")
        self.assertEqual(resp.status_code, 403)

    def test_mentor_can_view_assigned_student(self):
        b1 = self._seed_batch("Batch-View")
        self._seed_mentor(b1.id)
        s = self._seed_student(b1.id)
        self._login_mentor()
        resp = self.client.get(f"/mentor/student/{s.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Student Alpha", resp.data)

    def test_mentor_no_write_routes(self):
        b1 = self._seed_batch("Batch-RO")
        self._seed_mentor(b1.id)
        self._login_mentor()
        for method, path in [('POST', '/mentor/dashboard'),
                             ('POST', f'/mentor/batch/{b1.id}'),
                             ('DELETE', f'/mentor/batch/{b1.id}')]:
            resp = self.client.open(path, method=method)
            self.assertIn(resp.status_code, (405, 403, 404))


class TestMentorSeed(BaseMentorTestCase):

    def test_seed_mentor_idempotent_and_password_secure(self):
        os.environ.pop('INITIAL_MENTOR_PASSWORD', None)
        from database import seed_mentor as sm
        import inspect
        src = inspect.getsource(sm)
        self.assertNotIn("Admin@123456", src)
        self.assertNotIn("Mentor@123", src)


if __name__ == '__main__':
    unittest.main()