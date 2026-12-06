from pathlib import Path
import tempfile
import unittest

from utils.session_privacy_cleaner import (
    check_and_enforce_inactivity,
    clear_session_data,
    extend_session,
    get_inactivity_config,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class SessionPrivacyCleanerTests(unittest.TestCase):
    def test_timeout_value_is_configurable(self):
        default_cfg = get_inactivity_config({})
        self.assertEqual(default_cfg["timeout_seconds"], 1800)
        self.assertEqual(default_cfg["warning_seconds"], 120)

        custom_cfg = get_inactivity_config({
            "SESSION_TIMEOUT_SECONDS": "90",
            "SESSION_WARNING_SECONDS": "20",
        })
        self.assertEqual(custom_cfg["timeout_seconds"], 90)
        self.assertEqual(custom_cfg["warning_seconds"], 20)

    def test_after_timeout_no_resume_content_remains_in_memory_or_on_disk(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_upload = Path(tmpdir) / "uploaded_resume.pdf"
            temp_upload.write_text("CONFIDENTIAL RESUME CONTENT", encoding="utf-8")

            session_data = {
                "last_activity": 1000.0,
                "extracted_resume_text": "Alex Student Resume Text",
                "analysis_results": {"ats_score": 85},
                "notes": "Remember to review SQL joins",
                "uploaded_file_paths": [str(temp_upload)],
            }
            memory_store = {"cached_resume": "Alex Student Resume Text"}

            res = check_and_enforce_inactivity(
                session_data,
                memory_store=memory_store,
                now=1065.0,
                timeout_seconds=60,
                warning_seconds=15,
            )
            self.assertTrue(res["cleared"])
            self.assertNotIn("extracted_resume_text", session_data)
            self.assertNotIn("analysis_results", session_data)
            self.assertNotIn("notes", session_data)
            self.assertEqual(memory_store, {})
            self.assertFalse(temp_upload.exists())

    def test_warning_countdown_and_dismissing_warning_extends_session(self):
        session_data = {
            "last_activity": 1000.0,
            "extracted_resume_text": "Keep me while active",
        }
        # At t=1050 with timeout=60, warning=15 -> remaining=10 <= 15 -> show warning
        warn_res = check_and_enforce_inactivity(
            session_data,
            now=1050.0,
            timeout_seconds=60,
            warning_seconds=15,
        )
        self.assertFalse(warn_res["cleared"])
        self.assertTrue(warn_res["show_warning"])
        self.assertEqual(warn_res["remaining_seconds"], 10)

        # User dismisses warning / clicks Extend Session at t=1050
        extend_session(session_data, now=1050.0)

        # At t=1070 (would have expired without extend), session is still active!
        after_extend = check_and_enforce_inactivity(
            session_data,
            now=1070.0,
            timeout_seconds=60,
            warning_seconds=15,
        )
        self.assertFalse(after_extend["cleared"])
        self.assertFalse(after_extend["show_warning"])
        self.assertEqual(session_data["extracted_resume_text"], "Keep me while active")

    def test_clear_now_wipes_memory_and_disk_and_ui_routes_exist(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_upload = Path(tmpdir) / "resume.docx"
            temp_upload.write_text("secret", encoding="utf-8")
            session_data = {
                "resume_text": "Secret Resume",
                "notes": "Private Notes",
                "uploaded_file_paths": [str(temp_upload)],
            }
            res = clear_session_data(session_data)
            self.assertTrue(res["cleared"])
            self.assertEqual(res["files_deleted"], 1)
            self.assertNotIn("resume_text", session_data)
            self.assertFalse(temp_upload.exists())

        for tmpl_name in ("base.html", "index.html"):
            tmpl = (REPO_ROOT / "templates" / tmpl_name).read_text(encoding="utf-8")
            self.assertIn('id="btnClearMyDataNow"', tmpl)
            self.assertIn('id="inactivityWarningBanner"', tmpl)
            self.assertIn('id="inactivityCountdownSeconds"', tmpl)
            self.assertIn('id="btnExtendSession"', tmpl)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/session/extend", analysis_py)
        self.assertIn("/api/session/clear-now", analysis_py)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("enforce_inactivity_privacy_cleanup", routes_init)


if __name__ == "__main__":
    unittest.main()
