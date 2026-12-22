"""
Tests for Issue #2381: Admin Read-Only Student Support View & Audit Log.
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from utils.admin_support_view_service import (
    SupportViewError,
    end_support_session,
    get_active_support_view,
    get_support_view_audit_logs,
    is_write_request_blocked,
    start_support_session,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestAdminSupportView2381(unittest.TestCase):
    def test_reason_is_required_and_recorded_with_admin_student_time_in_audit_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "support_audit.db")

            with self.assertRaises(SupportViewError):
                start_support_session(admin_id="admin_1", student_id="stu_99", reason="", db_path=db_path)
            with self.assertRaises(SupportViewError):
                start_support_session(admin_id="admin_1", student_id="stu_99", reason="help", db_path=db_path)
            with self.assertRaises(SupportViewError):
                start_support_session(admin_id="admin_1", student_id="", reason="Valid ticket #101", db_path=db_path)

            sess: dict = {"user_id": "admin_1", "user_name": "Admin One"}
            state = start_support_session(
                admin_id="admin_1",
                student_id="stu_99",
                reason="Ticket #412: reproduce ATS missing section warning",
                session_store=sess,
                db_path=db_path,
            )
            self.assertTrue(state["active"])
            self.assertTrue(state["read_only"])
            self.assertEqual(sess["user_id"], "stu_99")

            logs = get_support_view_audit_logs(db_path=db_path)
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0]["admin_id"], "admin_1")
            self.assertEqual(logs[0]["student_id"], "stu_99")
            self.assertEqual(logs[0]["reason"], "Ticket #412: reproduce ATS missing section warning")
            self.assertEqual(logs[0]["status"], "active")
            self.assertTrue(logs[0]["started_at"])
            self.assertIsNone(logs[0]["ended_at"])

            # End session restores admin identity and timestamps audit log
            end_support_session(session_store=sess, db_path=db_path)
            self.assertEqual(sess["user_id"], "admin_1")
            self.assertIsNone(get_active_support_view(sess))

            logs_after = get_support_view_audit_logs(student_id="stu_99", db_path=db_path)
            self.assertEqual(logs_after[0]["status"], "ended")
            self.assertTrue(logs_after[0]["ended_at"])

    def test_write_requests_are_blocked_only_while_support_view_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "support_ro.db")
            sess: dict = {}

            # Inactive -> writes allowed
            self.assertFalse(is_write_request_blocked("POST", "/api/tracker/add", sess))

            start_support_session(
                admin_id="admin_2",
                student_id="stu_42",
                reason="Ticket #519: check tracker duplicate row",
                session_store=sess,
                db_path=db_path,
            )

            # Reads allowed
            self.assertFalse(is_write_request_blocked("GET", "/dashboard/abc", sess))
            self.assertFalse(is_write_request_blocked("HEAD", "/history", sess))

            # Ending the support session is allowed
            self.assertFalse(is_write_request_blocked("POST", "/admin/support-view/end", sess))
            self.assertFalse(is_write_request_blocked("POST", "/api/admin/support-view/end", sess))

            # All other mutating methods and endpoints are blocked
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                for path in ("/api/career-goals", "/tracker", "/api/profile/update", "/delete-account"):
                    self.assertTrue(
                        is_write_request_blocked(method, path, sess),
                        msg=f"Expected {method} {path} to be blocked during read-only support view",
                    )

            end_support_session(session_store=sess, db_path=db_path)
            self.assertFalse(is_write_request_blocked("POST", "/api/career-goals", sess))

    def test_banner_renders_mode_and_end_button_and_templates_parse(self):
        env = Environment(
            loader=FileSystemLoader(str(REPO_ROOT / "templates")),
            autoescape=True,
        )
        env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"
        env.globals["csrf_token"] = lambda: "test-csrf"

        for tpl_name in (
            "_support_view_banner.html",
            "admin_support_view.html",
            "admin_users.html",
            "base.html",
            "dashboard.html",
        ):
            env.parse((REPO_ROOT / "templates" / tpl_name).read_text(encoding="utf-8"), name=tpl_name)

        banner_tpl = env.get_template("_support_view_banner.html")
        # Inactive -> empty
        self.assertEqual(banner_tpl.render(admin_support_view=None).strip(), "")

        # Active -> visible banner with mode, student, admin, reason, and end form
        rendered = banner_tpl.render(
            admin_support_view={
                "active": True,
                "admin_id": "admin_root",
                "student_id": "stu_777",
                "reason": "Reproduce layout bug #999",
                "started_at": "2026-12-20T10:30:00Z",
            }
        )
        for token in (
            "adminSupportViewBanner",
            "READ-ONLY SUPPORT VIEW",
            "stu_777",
            "admin_root",
            "Reproduce layout bug #999",
            'action="/admin/support-view/end"',
            "End Support Session",
        ):
            self.assertIn(token, rendered)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("admin_support_view_bp", routes_init)
        self.assertIn("enforce_admin_support_read_only", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_admin_only_start_read_only_write_blocking_and_end(self):
        import config
        import utils.admin_support_view_service as sv_mod
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            orig_db = sv_mod.Config.DATABASE_PATH
            sv_mod.Config.DATABASE_PATH = str(Path(tmp) / "flask_support.db")
            try:
                # Non-admin student CANNOT open support console or start support view
                student_client = app.test_client()
                with student_client.session_transaction() as sess:
                    sess["user_id"] = "regular_student"
                self.assertEqual(student_client.get("/admin/support-view").status_code, 403)
                self.assertEqual(
                    student_client.post(
                        "/api/admin/support-view/start",
                        json={"student_id": "other", "reason": "Unauthorized check"},
                    ).status_code,
                    403,
                )
                self.assertEqual(student_client.get("/api/admin/support-view/audit-logs").status_code, 403)

                # Admin requires valid reason
                admin_client = app.test_client()
                admin_key = getattr(config, "ADMIN_SECRET_KEY", "admin-default-secret-key-2026")
                bad_start = admin_client.post(
                    "/api/admin/support-view/start",
                    headers={"X-Admin-Key": admin_key},
                    json={"student_id": "stu_target", "reason": ""},
                )
                self.assertEqual(bad_start.status_code, 400)

                # Admin starts valid read-only session
                ok_start = admin_client.post(
                    "/api/admin/support-view/start",
                    headers={"X-Admin-Key": admin_key},
                    json={"student_id": "stu_target", "reason": "Investigate ticket #88"},
                )
                self.assertEqual(ok_start.status_code, 200)

                # Banner renders on GET pages
                hist = admin_client.get("/history")
                self.assertEqual(hist.status_code, 200)
                self.assertIn(b"READ-ONLY SUPPORT VIEW", hist.data)

                # Write actions blocked cleanly with 403
                blocked = admin_client.post("/api/session/extend", json={})
                self.assertEqual(blocked.status_code, 403)
                self.assertEqual(blocked.get_json()["error"], "read_only_support_view")

                # Ending support session is allowed and restores writes
                end_res = admin_client.post("/api/admin/support-view/end", json={})
                self.assertEqual(end_res.status_code, 200)
                self.assertTrue(end_res.get_json()["ended"])

                unblocked = admin_client.post("/api/session/extend", json={})
                self.assertEqual(unblocked.status_code, 200)

                logs = admin_client.get("/api/admin/support-view/audit-logs", headers={"X-Admin-Key": admin_key})
                self.assertEqual(logs.status_code, 200)
                self.assertEqual(logs.get_json()["audit_logs"][0]["status"], "ended")
            finally:
                sv_mod.Config.DATABASE_PATH = orig_db


if __name__ == "__main__":
    unittest.main()
