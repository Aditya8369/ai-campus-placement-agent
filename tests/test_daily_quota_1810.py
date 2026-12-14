"""Tests for configurable per-account / per-session daily analysis quota (Issue #1810)."""

import concurrent.futures
import importlib.util
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _ensure_optional_test_deps() -> None:
    """Install lightweight stubs only when optional runtime deps are absent locally."""
    if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
        dotenv_mod = types.ModuleType("dotenv")
        dotenv_mod.load_dotenv = lambda *args, **kwargs: None
        sys.modules["dotenv"] = dotenv_mod

    if importlib.util.find_spec("PyPDF2") is None and "PyPDF2" not in sys.modules:
        pypdf2_mod = types.ModuleType("PyPDF2")
        errors_mod = types.ModuleType("PyPDF2.errors")

        class PdfReadError(Exception):
            pass

        errors_mod.PdfReadError = PdfReadError
        errors_mod.FileNotDecryptedError = PdfReadError
        errors_mod.DependencyError = PdfReadError
        pypdf2_mod.PdfReader = object
        pypdf2_mod.errors = errors_mod
        sys.modules["PyPDF2"] = pypdf2_mod
        sys.modules["PyPDF2.errors"] = errors_mod

    if importlib.util.find_spec("flask") is None and "flask" not in sys.modules:
        class _StubResponse:
            def __init__(self, payload, status_code=200):
                self._payload = payload
                self.status_code = status_code
                self.headers = {}

            def get_json(self):
                return self._payload

        class _StubFlaskModule(types.ModuleType):
            def __getattr__(self, _name):
                return lambda *args, **kwargs: None

        flask_mod = _StubFlaskModule("flask")
        flask_mod.session = {}
        flask_mod.request = types.SimpleNamespace(
            is_json=True,
            path="/api/analysis/start",
            headers={"Accept": "application/json"},
            remote_addr="127.0.0.1",
            environ={},
        )
        flask_mod.jsonify = lambda payload: _StubResponse(payload)
        flask_mod.make_response = lambda res, *_args: res if hasattr(res, "headers") else _StubResponse(res)
        flask_mod.render_template = lambda *args, **kwargs: "Rate Limit Exceeded"
        flask_mod.flash = lambda *args, **kwargs: None
        flask_mod.redirect = lambda *args, **kwargs: _StubResponse({}, 302)
        flask_mod.url_for = lambda *_a, **_k: "/"
        sys.modules["flask"] = flask_mod


HAS_REAL_FLASK = importlib.util.find_spec("flask") is not None
_ensure_optional_test_deps()

import config
import utils.rate_limiter as rate_limiter_mod
from utils.daily_quota_service import (
    DailyQuotaService,
    OP_ANALYSIS,
    format_reset_countdown,
    resolve_daily_quota_subject,
)
from utils.database import init_db


class _FixedClock:
    def __init__(self, start_dt: datetime):
        self.current = start_dt

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs) -> None:
        self.current += timedelta(**kwargs)


class DailyAnalysisQuotaTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "test_quota_1810.db")
        self._patches = [
            patch.object(config, "DATABASE_PATH", self.db_path),
            patch.object(config, "BASE_DIR", self._tmpdir.name),
            patch.object(config, "TIMEZONE", "Asia/Kolkata"),
            patch.object(config, "DAILY_LIMIT_ENABLED", True),
        ]
        for p in self._patches:
            p.start()
        init_db()
        rate_limiter_mod.limiter.reset()
        self.service = DailyQuotaService()

    def tearDown(self) -> None:
        rate_limiter_mod.limiter.reset()
        for p in reversed(self._patches):
            p.stop()
        self._tmpdir.cleanup()

    def test_configurable_account_counting_and_friendly_limit(self) -> None:
        tz = ZoneInfo("Asia/Kolkata")
        clock = _FixedClock(datetime(2026, 12, 13, 14, 30, 0, tzinfo=tz))

        with patch.dict(os.environ, {"DAILY_LIMIT_ANALYSIS": "3"}):
            st0 = self.service.get_quota_status("student_alice", OP_ANALYSIS, now_dt=clock.now())
            self.assertEqual(st0["limit"], 3)
            self.assertEqual(st0["remaining"], 3)
            self.assertEqual(st0["used"], 0)
            self.assertTrue(st0["allowed"])
            self.assertGreater(st0["reset_seconds"], 0)
            self.assertEqual(st0["reset_in_text"], format_reset_countdown(st0["reset_seconds"]))

            for expected_used in (1, 2, 3):
                ok, st = self.service.consume_quota("student_alice", OP_ANALYSIS, now_dt=clock.now())
                self.assertTrue(ok)
                self.assertEqual(st["used"], expected_used)
                self.assertEqual(st["remaining"], 3 - expected_used)

            blocked_ok, blocked_st = self.service.consume_quota("student_alice", OP_ANALYSIS, now_dt=clock.now())
            self.assertFalse(blocked_ok)
            self.assertFalse(blocked_st["allowed"])
            self.assertEqual(blocked_st["remaining"], 0)

            # Separate user account maintains its own independent daily limit
            other_ok, other_st = self.service.consume_quota("student_bob", OP_ANALYSIS, now_dt=clock.now())
            self.assertTrue(other_ok)
            self.assertEqual(other_st["remaining"], 2)

    def test_logged_out_session_quota_and_reset_at_midnight(self) -> None:
        tz = ZoneInfo("Asia/Kolkata")
        clock = _FixedClock(datetime(2026, 12, 13, 23, 55, 0, tzinfo=tz))

        anon_sess_a = {}
        anon_sess_b = {"user_id": "default_student"}
        subj_a = resolve_daily_quota_subject(anon_sess_a, include_anonymous_session=True)
        subj_b = resolve_daily_quota_subject(anon_sess_b, include_anonymous_session=True)
        self.assertTrue(subj_a.startswith("session:"))
        self.assertTrue(subj_b.startswith("session:"))
        self.assertNotEqual(subj_a, subj_b)
        self.assertEqual(resolve_daily_quota_subject(anon_sess_a, include_anonymous_session=True), subj_a)

        with patch.dict(os.environ, {"DAILY_LIMIT_ANALYSIS": "2"}):
            ok1, _ = self.service.consume_quota(subj_a, OP_ANALYSIS, now_dt=clock.now())
            ok2, _ = self.service.consume_quota(subj_a, OP_ANALYSIS, now_dt=clock.now())
            ok3, exhausted = self.service.consume_quota(subj_a, OP_ANALYSIS, now_dt=clock.now())
            self.assertTrue(ok1 and ok2)
            self.assertFalse(ok3)
            self.assertEqual(exhausted["remaining"], 0)

            # Different logged-out session still has full quota
            ok_b, st_b = self.service.consume_quota(subj_b, OP_ANALYSIS, now_dt=clock.now())
            self.assertTrue(ok_b)
            self.assertEqual(st_b["remaining"], 1)

            # Advance clock 6 minutes past midnight -> resets for new calendar day
            clock.advance(minutes=6)
            reset_st = self.service.get_quota_status(subj_a, OP_ANALYSIS, now_dt=clock.now())
            self.assertEqual(reset_st["usage_date"], "2026-12-14")
            self.assertEqual(reset_st["used"], 0)
            self.assertEqual(reset_st["remaining"], 2)
            self.assertTrue(reset_st["allowed"])

            after_ok, after_st = self.service.consume_quota(subj_a, OP_ANALYSIS, now_dt=clock.now())
            self.assertTrue(after_ok)
            self.assertEqual(after_st["remaining"], 1)

    def test_disable_flag_allows_requests_without_blocking(self) -> None:
        with patch.dict(os.environ, {"DAILY_LIMIT_ANALYSIS": "1", "DAILY_LIMIT_ENABLED": "false"}):
            for _ in range(3):
                ok, st = self.service.consume_quota("student_unbounded", OP_ANALYSIS)
                self.assertTrue(ok)
                self.assertFalse(st["enabled"])

    def test_concurrent_quota_consumption_never_exceeds_limit(self) -> None:
        tz = ZoneInfo("Asia/Kolkata")
        now = datetime(2026, 12, 13, 12, 0, 0, tzinfo=tz)
        with patch.dict(os.environ, {"DAILY_LIMIT_ANALYSIS": "4"}):
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                futures = [
                    pool.submit(self.service.consume_quota, "concurrent_user", OP_ANALYSIS, 1, now)
                    for _ in range(10)
                ]
                results = [f.result() for f in futures]
            allowed_count = sum(1 for ok, _ in results if ok)
            self.assertEqual(allowed_count, 4)

    def test_rate_limit_decorator_and_status_for_logged_out_session(self) -> None:
        logged_out_session = {}

        @rate_limiter_mod.rate_limit(max_requests=50, window_seconds=3600, scope="analyze", is_api=True)
        def dummy_analyze():
            return {"success": True}

        with patch.dict(
            os.environ, {"DAILY_LIMIT_ANALYSIS": "2", "RATE_LIMIT_ENABLED": "true", "RATE_LIMIT_ANALYZE": "50/hour"}
        ), patch("utils.daily_quota_service.daily_quota_service", self.service), patch(
            "flask.session", logged_out_session
        ):
            status_before = rate_limiter_mod.get_rate_limit_status(scope="analyze", client_ip="127.0.0.1")
            self.assertEqual(status_before["daily_limit"], 2)
            self.assertEqual(status_before["daily_remaining"], 2)
            self.assertGreater(status_before["daily_reset_seconds"], 0)
            self.assertTrue(status_before["daily_reset_in_text"])

            res1 = dummy_analyze()
            self.assertEqual(res1.headers.get("X-Daily-Remaining"), "1")
            res2 = dummy_analyze()
            self.assertEqual(res2.headers.get("X-Daily-Remaining"), "0")

            res3 = dummy_analyze()
            self.assertEqual(res3.status_code, 429)
            body = res3.get_json()
            self.assertFalse(body["success"])
            self.assertEqual(body["error"], "Daily Quota Exceeded")
            self.assertIn("reached your daily limit", body["message"].lower())
            self.assertIn("resets at midnight", body["message"].lower())
            self.assertEqual(body["daily_remaining"], 0)

    def test_ui_template_shows_remaining_analyses_and_reset_time(self) -> None:
        index_html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("analyzeDailyQuotaIndicator", index_html)
        self.assertIn("analyzeDailyRemaining", index_html)
        self.assertIn("analyze_quota.daily_remaining", index_html)
        self.assertIn("analyze_quota.daily_limit", index_html)
        self.assertIn("Resets at midnight", index_html)

        rate_limit_js = (PROJECT_ROOT / "static" / "js" / "modules" / "rate_limit.js").read_text(encoding="utf-8")
        self.assertIn("X-Daily-Remaining", rate_limit_js)
        self.assertIn("customMessage", rate_limit_js)


if __name__ == "__main__":
    unittest.main()
