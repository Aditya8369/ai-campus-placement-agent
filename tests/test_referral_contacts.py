"""
Unit and integration tests for Private Referral Contacts, Permissions, and Follow-Up Reminders (#1219).
"""

from __future__ import annotations

from datetime import date, timedelta
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without optional packages.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    import jinja2  # type: ignore
    from bs4 import BeautifulSoup  # type: ignore
    HAS_TEMPLATE_DEPS = True
except ImportError:
    HAS_TEMPLATE_DEPS = False

from db.migrations import (
    _migration_001_core_schema,
    _migration_003_tracker_and_events,
    _migration_007_monitoring_and_practice,
    _migration_022_referral_contacts,
)
from utils.referral_contacts_service import (
    create_referral_contact,
    delete_referral_contact,
    get_due_contact_followups,
    get_referral_contact,
    list_referral_contacts,
    sync_contact_followup_reminders,
    update_referral_contact,
)


class TestReferralContactsCRUDPermissionsAndSecurity(unittest.TestCase):
    """Tests creation, edits, application linking, privacy permissions, bounds, and XSS escaping."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "contacts_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_001_core_schema(cur)
        _migration_003_tracker_and_events(cur)
        _migration_022_referral_contacts(cur)
        # Check idempotency of migration 022
        _migration_022_referral_contacts(cur)

        cur.execute(
            """
            INSERT INTO job_applications (id, student_id, company_name, role_title, status, application_date)
            VALUES ('app-owner-1', 'owner_a', 'Stripe', 'Backend SDE', 'Applied', '2026-12-01'),
                   ('app-other-1', 'owner_b', 'Google', 'SWE', 'Applied', '2026-12-01')
            """
        )
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_create_edit_link_application_and_owner_permissions(self) -> None:
        today = date(2026, 12, 10)
        created = create_referral_contact(
            "owner_a",
            {
                "name": "Meera <script>alert(1)</script> Nair",
                "role": "Staff Engineer",
                "company": "Stripe",
                "source": "College Alumni",
                "contact_link": "https://www.linkedin.com/in/meera-nair",
                "outreach_status": "planned",
                "next_follow_up_date": today.isoformat(),
                "application_id": "app-owner-1",
            },
            conn=self.conn,
            reference_date=today,
        )
        self.assertEqual(created["outreach_status"], "planned")
        self.assertEqual(created["application_id"], "app-owner-1")
        self.assertIn("Stripe", created["application_label"])
        self.assertTrue(created["is_follow_up_due"])
        self.assertNotIn("<script>", created["escaped"]["name"])
        self.assertIn("&lt;script&gt;", created["escaped"]["name"])

        # Edit status -> messaged -> referred
        updated = update_referral_contact(
            "owner_a",
            created["id"],
            {"outreach_status": "referred", "next_follow_up_date": (today + timedelta(days=5)).isoformat()},
            conn=self.conn,
            reference_date=today,
        )
        self.assertEqual(updated["outreach_status"], "referred")
        self.assertFalse(updated["is_follow_up_due"])

        # Another user CANNOT view, edit, delete, or list owner_a's contact
        self.assertEqual(list_referral_contacts("owner_b", conn=self.conn), [])
        with self.assertRaises(PermissionError):
            get_referral_contact("owner_b", created["id"], conn=self.conn)
        with self.assertRaises(PermissionError):
            update_referral_contact("owner_b", created["id"], {"outreach_status": "messaged"}, conn=self.conn)
        with self.assertRaises(PermissionError):
            delete_referral_contact("owner_b", created["id"], conn=self.conn)

        # Cannot link a contact to another user's application
        with self.assertRaises(PermissionError):
            create_referral_contact(
                "owner_a",
                {"name": "Rohan", "company": "Google", "application_id": "app-other-1"},
                conn=self.conn,
            )

        self.assertTrue(delete_referral_contact("owner_a", created["id"], conn=self.conn))

    def test_enforces_field_lengths_and_rejects_unsafe_links(self) -> None:
        with self.assertRaises(ValueError):
            create_referral_contact(
                "owner_a",
                {"name": "A" * 101, "company": "Stripe"},
                conn=self.conn,
            )
        with self.assertRaises(ValueError):
            create_referral_contact(
                "owner_a",
                {"name": "Alex", "company": "Stripe", "contact_link": "javascript:alert(1)"},
                conn=self.conn,
            )
        with self.assertRaises(ValueError):
            create_referral_contact(
                "owner_a",
                {"name": "Alex", "company": "Stripe", "outreach_status": "invalid_stage"},
                conn=self.conn,
            )


class TestReferralContactFollowUpReminders(unittest.TestCase):
    """Verifies contact follow-up due dates appear in dashboard list and deadline reminders."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "contacts_reminders.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_001_core_schema(cur)
        _migration_003_tracker_and_events(cur)
        _migration_007_monitoring_and_practice(cur)
        _migration_022_referral_contacts(cur)
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS application_deadline_reminders (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                source_type TEXT NOT NULL DEFAULT 'job_application',
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                company_name TEXT NOT NULL,
                deadline_date TEXT NOT NULL,
                urgency_level TEXT NOT NULL DEFAULT 'upcoming',
                is_acknowledged INTEGER NOT NULL DEFAULT 0,
                notification_dispatched_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, source_id, deadline_date)
            )
            """
        )
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_due_followup_appears_on_due_date_and_triggers_reminder_upsert(self) -> None:
        due_date = date(2026, 12, 15)
        future_date = due_date + timedelta(days=10)

        due_contact = create_referral_contact(
            "stu_rem_1",
            {
                "name": "Kabir Mehta",
                "role": "Engineering Manager",
                "company": "Atlassian",
                "source": "Alumni",
                "outreach_status": "messaged",
                "next_follow_up_date": due_date.isoformat(),
            },
            conn=self.conn,
            reference_date=due_date,
        )
        create_referral_contact(
            "stu_rem_1",
            {
                "name": "Future Contact",
                "role": "Recruiter",
                "company": "Nvidia",
                "outreach_status": "planned",
                "next_follow_up_date": future_date.isoformat(),
            },
            conn=self.conn,
            reference_date=due_date,
        )

        due_list = get_due_contact_followups("stu_rem_1", reference_date=due_date, conn=self.conn)
        self.assertEqual([c["id"] for c in due_list], [due_contact["id"]])

        synced = sync_contact_followup_reminders(self.conn, "stu_rem_1", today=due_date, lead_days=3)
        self.assertEqual(len(synced), 1)
        self.assertEqual(synced[0]["source_type"], "referral_contact")
        self.assertEqual(synced[0]["urgency_level"], "critical")
        self.assertIn("Kabir Mehta", synced[0]["title"])

        row = self.conn.execute(
            "SELECT * FROM application_deadline_reminders WHERE student_id = ? AND source_type = 'referral_contact'",
            ("stu_rem_1",),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["deadline_date"], due_date.isoformat())

    @unittest.skipUnless(HAS_FLASK, "Flask required to import utils.deadline_reminders")
    def test_scan_and_generate_student_reminders_includes_contacts(self) -> None:
        import utils.deadline_reminders as rem_mod
        import utils.database as db_mod

        due_date = date(2026, 12, 15)
        create_referral_contact(
            "stu_rem_2",
            {"name": "Ananya Rao", "company": "Stripe", "next_follow_up_date": due_date.isoformat()},
            conn=self.conn,
        )
        orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        try:
            reminders = rem_mod.scan_and_generate_student_reminders("stu_rem_2", reference_date=due_date)
        finally:
            db_mod.DATABASE_PATH = orig_db_path

        contact_rems = [r for r in reminders if r.get("source_type") == "referral_contact"]
        self.assertEqual(len(contact_rems), 1)
        self.assertIn("Ananya Rao", contact_rems[0]["title"])


@unittest.skipUnless(HAS_TEMPLATE_DEPS, "jinja2 and bs4 required for template checks")
class TestReferralContactTemplates(unittest.TestCase):
    """Validates tracker Contacts section and dashboard follow-ups banner escape unsafe output."""

    def test_dashboard_followup_banner_escapes_contact_fields(self) -> None:
        raw_html = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        marker = "<!-- Due Referral & Networking Follow-Ups (#1219) -->"
        end_marker = "<!-- Revision Comparison Notification Banner (#297) -->"
        snippet = raw_html[raw_html.index(marker):raw_html.index(end_marker)]

        env = jinja2.Environment(autoescape=True)
        rendered = env.from_string(snippet).render(
            due_contact_followups=[
                {
                    "name": "<script>alert(1)</script>Ananya",
                    "role": "SWE",
                    "company": "Stripe",
                    "status_label": "Messaged",
                    "next_follow_up_date": "2026-12-15",
                    "application_label": "Stripe — SDE",
                    "application_url": "/applications#row-1",
                }
            ]
        )
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;Ananya", rendered)
        soup = BeautifulSoup(rendered, "html.parser")
        self.assertIsNotNone(soup.find(id="dueContactFollowupsBanner"))


@unittest.skipUnless(HAS_FLASK, "Flask required for route permissions tests")
class TestReferralContactRoutePermissions(unittest.TestCase):
    """Tests HTTP auth and cross-user isolation on /api/contacts."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "contact_routes.db")

        import utils.database as db_mod
        from routes.tracker import tracker_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.config["TESTING"] = True
        self.app.config["ENFORCE_LOGIN_IN_TESTS"] = True
        self.app.register_blueprint(tracker_bp)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_unauthenticated_rejected_and_owner_isolated(self) -> None:
        self.assertEqual(self.client.get("/api/contacts").status_code, 401)

        with self.client.session_transaction() as sess:
            sess["user_id"] = "user_alpha"

        create_resp = self.client.post(
            "/api/contacts",
            json={"name": "Priya", "company": "Google", "outreach_status": "planned"},
        )
        self.assertEqual(create_resp.status_code, 201)
        contact_id = create_resp.get_json()["contact"]["id"]

        # Switch session to another user
        with self.client.session_transaction() as sess:
            sess["user_id"] = "user_beta"

        self.assertEqual(self.client.get("/api/contacts").get_json()["contacts"], [])
        self.assertEqual(self.client.get(f"/api/contacts/{contact_id}").status_code, 403)
        self.assertEqual(
            self.client.patch(f"/api/contacts/{contact_id}", json={"outreach_status": "replied"}).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/contacts/{contact_id}").status_code, 403)


if __name__ == "__main__":
    unittest.main()
