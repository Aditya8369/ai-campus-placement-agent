import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch


def _ensure_optional_stubs():
    if "dotenv" not in sys.modules:
        try:
            import dotenv  # noqa: F401
        except ImportError:
            mod = types.ModuleType("dotenv")
            mod.load_dotenv = lambda *args, **kwargs: False
            sys.modules["dotenv"] = mod

    if "flask" not in sys.modules:
        try:
            import flask  # noqa: F401
        except ImportError:
            flask_stub = types.ModuleType("flask")
            flask_stub.request = types.SimpleNamespace(headers={}, remote_addr="127.0.0.1", path="/")
            flask_stub.jsonify = lambda *a, **kw: (a, kw)
            flask_stub.flash = lambda *a, **kw: None
            flask_stub.redirect = lambda *a, **kw: None
            flask_stub.url_for = lambda endpoint, **kw: f"/{endpoint}"
            flask_stub.make_response = lambda *a, **kw: None
            flask_stub.render_template = lambda *a, **kw: ""
            flask_stub.session = {}
            flask_stub.current_app = types.SimpleNamespace(config={})
            flask_stub.Blueprint = lambda *a, **kw: object()
            sys.modules["flask"] = flask_stub


_ensure_optional_stubs()

import config  # noqa: E402
from utils.cleanup import cleanup_expired_files, cleanup_old_files  # noqa: E402
from utils.database import create_interview_session, get_db_connection, init_db, save_analysis  # noqa: E402


PROJECT_ROOT = Path(__file__).resolve().parent.parent
FAKE_NOW = 1_800_000_000.0  # Fixed deterministic reference epoch


def _set_fake_mtime(path: Path, mtime: float) -> None:
    os.utime(path, (mtime, mtime))


class TestFileRetentionCleanup(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        root = Path(self._tmpdir.name)
        self.upload_dir = root / "uploads"
        self.report_dir = root / "reports"
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = root / "test_retention.db"

        self._orig_upload = config.UPLOAD_FOLDER
        self._orig_report = config.REPORT_FOLDER
        self._orig_db = config.DATABASE_PATH
        self._orig_cfg_db = getattr(config.Config, "DATABASE_PATH", self._orig_db)
        self._orig_days = getattr(config, "FILE_RETENTION_DAYS", 7)
        self._orig_upload_days = getattr(config, "UPLOAD_RETENTION_DAYS", 7)
        self._orig_report_days = getattr(config, "REPORT_RETENTION_DAYS", 7)

        config.UPLOAD_FOLDER = self.upload_dir
        config.REPORT_FOLDER = self.report_dir
        config.DATABASE_PATH = self.db_path
        config.Config.DATABASE_PATH = str(self.db_path)
        config.FILE_RETENTION_DAYS = 7
        config.UPLOAD_RETENTION_DAYS = 7
        config.REPORT_RETENTION_DAYS = 7

        init_db()

    def tearDown(self):
        config.UPLOAD_FOLDER = self._orig_upload
        config.REPORT_FOLDER = self._orig_report
        config.DATABASE_PATH = self._orig_db
        config.Config.DATABASE_PATH = self._orig_cfg_db
        config.FILE_RETENTION_DAYS = self._orig_days
        config.UPLOAD_RETENTION_DAYS = self._orig_upload_days
        config.REPORT_RETENTION_DAYS = self._orig_report_days
        self._tmpdir.cleanup()

    def test_retention_period_configured_and_documented(self):
        self.assertIsInstance(self._orig_days, int)
        self.assertGreaterEqual(self._orig_days, 1)
        self.assertEqual(config.Config.FILE_RETENTION_DAYS, self._orig_days)

        env_doc = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        readme_doc = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("FILE_RETENTION_DAYS", env_doc)
        self.assertIn("FILE_RETENTION_DAYS", readme_doc)

    def test_removes_expired_files_older_than_configured_days_using_fake_timestamps(self):
        # Create .gitkeep, fresh files (2 days old), and expired files (10 days old)
        gitkeep = self.upload_dir / ".gitkeep"
        gitkeep.write_text("", encoding="utf-8")
        _set_fake_mtime(gitkeep, FAKE_NOW - (30 * 86400))

        fresh_upload = self.upload_dir / "fresh_resume.pdf"
        fresh_upload.write_text("recent resume", encoding="utf-8")
        _set_fake_mtime(fresh_upload, FAKE_NOW - (2 * 86400))

        fresh_report = self.report_dir / "fresh_report.pdf"
        fresh_report.write_text("recent report", encoding="utf-8")
        _set_fake_mtime(fresh_report, FAKE_NOW - (6 * 86400))

        old_upload = self.upload_dir / "expired_resume.pdf"
        old_upload.write_text("expired resume PII", encoding="utf-8")
        _set_fake_mtime(old_upload, FAKE_NOW - (10 * 86400))

        old_report = self.report_dir / "expired_report.pdf"
        old_report.write_text("expired report PII", encoding="utf-8")
        _set_fake_mtime(old_report, FAKE_NOW - (8 * 86400))

        # Verify dry_run=True inspects without deleting
        dry_stats = cleanup_expired_files(dry_run=True, reference_time=FAKE_NOW)
        self.assertEqual(dry_stats["files_removed"], 2)
        self.assertTrue(old_upload.exists())
        self.assertTrue(old_report.exists())

        # Actual cleanup using config.FILE_RETENTION_DAYS (7) and fake current timestamp
        stats = cleanup_expired_files(reference_time=FAKE_NOW)
        self.assertEqual(stats["files_scanned"], 4)
        self.assertEqual(stats["files_removed"], 2)
        self.assertEqual(stats["files_kept"], 2)
        self.assertFalse(old_upload.exists())
        self.assertFalse(old_report.exists())
        self.assertTrue(fresh_upload.exists())
        self.assertTrue(fresh_report.exists())
        self.assertTrue(gitkeep.exists())

    def test_custom_retention_days_and_disabled_zero_setting(self):
        four_day_old = self.upload_dir / "four_days.pdf"
        four_day_old.write_text("4d resume", encoding="utf-8")
        _set_fake_mtime(four_day_old, FAKE_NOW - (4 * 86400))

        # When retention is 0 (disabled), files are untouched
        config.FILE_RETENTION_DAYS = 0
        config.UPLOAD_RETENTION_DAYS = 0
        config.REPORT_RETENTION_DAYS = 0
        disabled_stats = cleanup_expired_files(reference_time=FAKE_NOW)
        self.assertEqual(disabled_stats["files_removed"], 0)
        self.assertTrue(four_day_old.exists())

        # When configured to 3 days, the 4-day-old file is removed
        config.FILE_RETENTION_DAYS = 3
        config.UPLOAD_RETENTION_DAYS = 3
        config.REPORT_RETENTION_DAYS = 3
        stats = cleanup_expired_files(reference_time=FAKE_NOW)
        self.assertEqual(stats["files_removed"], 1)
        self.assertFalse(four_day_old.exists())

    def test_files_tied_to_recent_or_active_sessions_are_kept(self):
        recent_aid = "recent-analysis-1503"
        active_interview_aid = "active-interview-1503"
        old_aid = "expired-analysis-1503"

        recent_created_str = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(FAKE_NOW - (2 * 86400)))
        expired_created_str = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(FAKE_NOW - (25 * 86400)))

        save_analysis(recent_aid, "recent_cv.pdf", "ExampleCorp", "SWE", {"resume_analysis": {"ats_score": 80}})
        save_analysis(active_interview_aid, "active_cv.pdf", "ExampleCorp", "SWE", {"resume_analysis": {"ats_score": 85}})
        save_analysis(old_aid, "archived_cv.pdf", "OldCorp", "SWE", {"resume_analysis": {"ats_score": 60}})

        conn = get_db_connection()
        try:
            conn.execute("UPDATE analyses SET created_at = ? WHERE id = ?", (recent_created_str, recent_aid))
            conn.execute("UPDATE analyses SET created_at = ? WHERE id = ?", (expired_created_str, active_interview_aid))
            conn.execute("UPDATE analyses SET created_at = ? WHERE id = ?", (expired_created_str, old_aid))
            conn.commit()
        finally:
            conn.close()

        # Incomplete/active interview keeps its linked upload/report even if analysis row is older
        create_interview_session("sess-active-1503", active_interview_aid, [{"index": 0, "question": "Q1"}])

        # Give ALL files old filesystem mtimes (> 7 days) so only recent/active session protection keeps them
        old_mtime = FAKE_NOW - (15 * 86400)
        recent_upload = self.upload_dir / f"{recent_aid}_recent_cv.pdf"
        recent_report = self.report_dir / f"report_{recent_aid}.pdf"
        active_upload = self.upload_dir / "active_cv.pdf"
        expired_upload = self.upload_dir / f"{old_aid}_archived_cv.pdf"
        expired_report = self.report_dir / f"report_{old_aid}.pdf"

        for f in (recent_upload, recent_report, active_upload, expired_upload, expired_report):
            f.write_text(f"data for {f.name}", encoding="utf-8")
            _set_fake_mtime(f, old_mtime)

        stats = cleanup_old_files(retention_days=7, reference_time=FAKE_NOW)

        self.assertEqual(stats["files_removed"], 2)
        self.assertEqual(stats["files_kept_recent_session"], 3)

        # Files tied to recent analysis or active interview session stay on disk
        self.assertTrue(recent_upload.exists())
        self.assertTrue(recent_report.exists())
        self.assertTrue(active_upload.exists())

        # Files tied only to expired session are removed
        self.assertFalse(expired_upload.exists())
        self.assertFalse(expired_report.exists())

    def test_backward_compatible_max_age_hours_behavior(self):
        fresh = self.upload_dir / "fresh.pdf"
        fresh.write_text("fresh", encoding="utf-8")
        expired = self.report_dir / "old.pdf"
        expired.write_text("old", encoding="utf-8")
        past = time.time() - (48 * 3600)
        _set_fake_mtime(expired, past)

        with patch("utils.cleanup.time.time", return_value=past + (48 * 3600)):
            stats = cleanup_expired_files(max_age_hours=24)

        self.assertEqual(stats["files_removed"], 1)
        self.assertFalse(expired.exists())
        self.assertTrue(fresh.exists())


if __name__ == "__main__":
    unittest.main()
