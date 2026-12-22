"""
Tests for Issue #2379: Private Email Forwarding & Confirmed Application Drafts.
"""

from __future__ import annotations

import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment

from utils.tracker_email_forwarding_service import (
    EmailForwardingError,
    add_allowed_forwarding_sender,
    confirm_tracker_draft,
    discard_tracker_draft,
    get_or_create_forwarding_profile,
    ingest_forwarded_email,
    list_tracker_drafts,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestTrackerEmailForwarding2379(unittest.TestCase):
    def test_forwarded_email_creates_draft_discards_body_and_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "fwd_drafts.db")
            saved_calls = []

            def fake_save_job_application(**kwargs):
                saved_calls.append(kwargs)

            p1 = get_or_create_forwarding_profile(
                student_id="stu_fwd_1",
                allowed_sender_email="ananya@college.edu",
                db_path=db_path,
            )
            p2 = get_or_create_forwarding_profile(
                student_id="stu_fwd_2",
                allowed_sender_email="other@college.edu",
                db_path=db_path,
            )
            self.assertNotEqual(p1["forwarding_address"], p2["forwarding_address"])
            self.assertIn("@", p1["forwarding_address"])

            canary_body = (
                "Thank you for applying to Stripe for the Backend Software Engineer role. "
                "Your technical interview is scheduled on 2026-12-28. "
                "SECRET_CANARY_EMAIL_BODY_NEVER_STORE_9911"
            )
            res = ingest_forwarded_email(
                to_address=p1["forwarding_address"],
                from_address="Ananya <ananya@college.edu>",
                subject="Fwd: Interview invitation at Stripe",
                body=canary_body,
                db_path=db_path,
            )
            self.assertTrue(res["accepted"])
            self.assertFalse(res["saved_to_tracker"])
            self.assertTrue(res["body_discarded"])

            draft = res["draft"]
            self.assertEqual(draft["detected_company"], "Stripe")
            self.assertIn("Backend Software Engineer", draft["detected_role"])
            self.assertEqual(draft["detected_date"], "2026-12-28")
            self.assertEqual(draft["suggested_status"], "Interview")
            self.assertEqual(draft["draft_status"], "pending")

            # Must NOT have saved to tracker automatically before confirmation
            self.assertEqual(saved_calls, [])

            # Email body must NOT be stored anywhere in schema or rows
            conn = sqlite3.connect(db_path)
            cols = {row[1] for row in conn.execute("PRAGMA table_info(tracker_email_drafts)").fetchall()}
            rows_dump = str(conn.execute("SELECT * FROM tracker_email_drafts").fetchall())
            conn.close()
            self.assertNotIn("email_body", cols)
            self.assertNotIn("body", cols)
            self.assertNotIn("SECRET_CANARY_EMAIL_BODY_NEVER_STORE_9911", rows_dump)
            self.assertNotIn("SECRET_CANARY_EMAIL_BODY_NEVER_STORE_9911", str(res))

            # Cross-student confirmation blocked
            with self.assertRaises(EmailForwardingError):
                confirm_tracker_draft(
                    student_id="stu_fwd_2",
                    draft_id=draft["id"],
                    save_fn=fake_save_job_application,
                    db_path=db_path,
                )

            # Student confirms (editing role slightly) -> saves to tracker once confirmed
            confirmed = confirm_tracker_draft(
                student_id="stu_fwd_1",
                draft_id=draft["id"],
                overrides={"company_name": "Stripe", "role_title": "SDE-1 Backend"},
                save_fn=fake_save_job_application,
                db_path=db_path,
            )
            self.assertTrue(confirmed["confirmed"])
            self.assertEqual(len(saved_calls), 1)
            self.assertEqual(saved_calls[0]["company_name"], "Stripe")
            self.assertEqual(saved_calls[0]["role_title"], "SDE-1 Backend")
            self.assertEqual(saved_calls[0]["application_date"], "2026-12-28")
            self.assertEqual(list_tracker_drafts("stu_fwd_1", status_filter="pending", db_path=db_path), [])

    def test_unknown_senders_and_attachments_are_ignored_safely(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "fwd_security.db")
            profile = get_or_create_forwarding_profile(
                student_id="stu_sec",
                allowed_sender_email="verified@campus.edu",
                db_path=db_path,
            )

            # 1. Unknown sender -> ignored safely, zero drafts created
            unknown_sender_res = ingest_forwarded_email(
                to_address=profile["forwarding_address"],
                from_address="phisher@evil.example",
                subject="Offer from Google",
                body="Offer letter attached",
                attachments=[{"filename": "payload.exe", "bytes": "MZ..."}],
                db_path=db_path,
            )
            self.assertFalse(unknown_sender_res["accepted"])
            self.assertTrue(unknown_sender_res["ignored"])
            self.assertEqual(unknown_sender_res["reason"], "unknown_sender")
            self.assertEqual(list_tracker_drafts("stu_sec", db_path=db_path), [])

            # 2. Unknown target forwarding address -> ignored safely
            unknown_addr_res = ingest_forwarded_email(
                to_address="random_bad_token@inbound.campus-agent.local",
                from_address="verified@campus.edu",
                subject="Interview at Microsoft",
                body="Date: 2026-12-30",
                db_path=db_path,
            )
            self.assertFalse(unknown_addr_res["accepted"])
            self.assertTrue(unknown_addr_res["ignored"])

            # 3. Valid sender WITH attachments -> attachments safely ignored & never stored
            with_attach = ingest_forwarded_email(
                to_address=profile["forwarding_address"],
                from_address="verified@campus.edu",
                subject="Application at Adobe for MTS-1 position",
                body="Submitted on 19 Dec 2026.",
                attachments=[
                    {"filename": "resume.pdf", "content": "binary-blob"},
                    {"filename": "script.js", "content": "alert(1)"},
                ],
                db_path=db_path,
            )
            self.assertTrue(with_attach["accepted"])
            self.assertEqual(with_attach["attachments_ignored_count"], 2)

            conn = sqlite3.connect(db_path)
            raw_rows = str(conn.execute("SELECT * FROM tracker_email_drafts").fetchall())
            conn.close()
            self.assertNotIn("script.js", raw_rows)
            self.assertNotIn("binary-blob", raw_rows)

            # Rotating address invalidates old forwarding address cleanly
            rotated = get_or_create_forwarding_profile(student_id="stu_sec", rotate=True, db_path=db_path)
            self.assertNotEqual(rotated["forwarding_address"], profile["forwarding_address"])
            old_addr_res = ingest_forwarded_email(
                to_address=profile["forwarding_address"],
                from_address="verified@campus.edu",
                subject="Test old address",
                body="2026-12-21",
                db_path=db_path,
            )
            self.assertTrue(old_addr_res["ignored"])

            # Discard removes draft cleanly
            draft_id = with_attach["draft"]["id"]
            self.assertTrue(discard_tracker_draft(student_id="stu_sec", draft_id=draft_id, db_path=db_path))
            self.assertEqual(list_tracker_drafts("stu_sec", db_path=db_path), [])

            add_allowed_forwarding_sender(student_id="stu_sec", sender_email="alt@gmail.com", db_path=db_path)
            self.assertIn("alt@gmail.com", get_or_create_forwarding_profile("stu_sec", db_path=db_path)["allowed_senders"])

    def test_template_syntax_and_blueprint_registration(self):
        env = Environment(autoescape=True)
        for path_str in (
            "templates/tracker_forwarding.html",
            "templates/applications.html",
            "templates/base.html",
        ):
            src = (REPO_ROOT / path_str).read_text(encoding="utf-8")
            env.parse(src, name=path_str)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("tracker_forwarding_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_forwarding_workflow(self):
        import utils.tracker_email_forwarding_service as fwd_mod
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            orig_db = fwd_mod.Config.DATABASE_PATH
            fwd_mod.Config.DATABASE_PATH = str(Path(tmp) / "flask_fwd.db")
            try:
                client = app.test_client()
                with client.session_transaction() as sess:
                    sess["user_id"] = "fwd_http_user"
                    sess["user_email"] = "student@edu.in"

                page = client.get("/tracker/forwarding")
                self.assertEqual(page.status_code, 200)
                addr = client.get("/api/tracker/forwarding/profile").get_json()["profile"]["forwarding_address"]

                ing = client.post(
                    "/api/tracker/forwarding/inbound",
                    json={
                        "to": addr,
                        "from": "student@edu.in",
                        "subject": "Fwd: Application at Microsoft for SDE Intern role",
                        "body": "Date: 2026-12-22. SECRET_BODY_TEXT",
                        "attachments": [{"filename": "bad.exe"}],
                    },
                )
                self.assertEqual(ing.status_code, 200)
                self.assertTrue(ing.get_json()["accepted"])
                self.assertTrue(ing.get_json()["body_discarded"])
                self.assertEqual(ing.get_json()["attachments_ignored_count"], 1)

                drafts = client.get("/api/tracker/forwarding/drafts").get_json()
                self.assertEqual(drafts["count"], 1)
            finally:
                fwd_mod.Config.DATABASE_PATH = orig_db


if __name__ == "__main__":
    unittest.main()
