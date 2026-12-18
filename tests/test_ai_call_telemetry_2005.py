"""Tests for Issue #2005: per-agent AI call duration, outcome telemetry, and 24h admin aggregation."""

import sqlite3
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

try:
    import flask  # noqa: F401
except ImportError:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.request = None
    _flask_stub.jsonify = lambda *a, **kw: None
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda *a, **kw: None
    _flask_stub.url_for = lambda *a, **kw: ""
    _flask_stub.make_response = lambda *a, **kw: None
    _flask_stub.render_template = lambda *a, **kw: ""
    _flask_stub.session = {}
    sys.modules["flask"] = _flask_stub

import utils.database  # noqa: F401

from utils.ai_metrics import (
    OUTCOME_BLOCKED,
    OUTCOME_RATE_LIMIT,
    OUTCOME_SUCCESS,
    OUTCOME_TIMEOUT,
    get_ai_metrics_summary,
    get_last_24h_agent_telemetry,
    init_ai_metrics_table,
    normalize_ai_outcome,
    record_ai_call_metric,
    set_current_ai_agent,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestAICallTelemetry2005(unittest.TestCase):
    def _make_temp_db(self):
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        db_file = Path(tmpdir.name) / "ai_telemetry_2005.db"

        def _get_conn():
            conn = sqlite3.connect(str(db_file))
            conn.row_factory = sqlite3.Row
            return conn

        return db_file, _get_conn

    def test_outcome_normalization_covers_all_required_states(self):
        self.assertEqual(normalize_ai_outcome(True), OUTCOME_SUCCESS)
        self.assertEqual(normalize_ai_outcome(False, error_type="AITimeoutError"), OUTCOME_TIMEOUT)
        self.assertEqual(normalize_ai_outcome(False, error_type="AIRateLimitError"), OUTCOME_RATE_LIMIT)
        self.assertEqual(normalize_ai_outcome(False, error_type="SafetyBlockedError"), OUTCOME_BLOCKED)
        self.assertEqual(normalize_ai_outcome(False, outcome="rate limit"), OUTCOME_RATE_LIMIT)
        self.assertEqual(normalize_ai_outcome(False, outcome="blocked"), OUTCOME_BLOCKED)

    def test_records_duration_outcome_and_agent_without_user_content(self):
        _, get_conn = self._make_temp_db()
        with patch("utils.database.get_db_connection", side_effect=get_conn):
            token = set_current_ai_agent("interview_agent")
            try:
                m_id = record_ai_call_metric(
                    feature="interview",
                    model="gemini-2.5-flash",
                    latency_ms=425.75,
                    success=False,
                    error_type="AITimeoutError",
                )
            finally:
                # Reset context var via token if supported
                if hasattr(token, "var"):
                    token.var.reset(token)

            conn = get_conn()
            try:
                init_ai_metrics_table(conn)
                row = conn.execute("SELECT * FROM ai_call_metrics WHERE id = ?", (m_id,)).fetchone()
                self.assertIsNotNone(row)
                self.assertEqual(row["agent_name"], "interview_agent")
                self.assertEqual(row["outcome"], OUTCOME_TIMEOUT)
                self.assertEqual(row["latency_ms"], 425.75)
                self.assertEqual(row["success"], 0)

                cols = {c[1].lower() for c in conn.execute("PRAGMA table_info(ai_call_metrics)").fetchall()}
                for forbidden in ("prompt", "resume", "resume_text", "user_content", "response_text"):
                    self.assertNotIn(forbidden, cols)
            finally:
                conn.close()

    def test_last_24h_aggregation_per_agent_avg_p95_and_error_counts(self):
        _, get_conn = self._make_temp_db()
        now = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)

        with patch("utils.database.get_db_connection", side_effect=get_conn):
            # Inside 24h window: coordinator (3 calls)
            record_ai_call_metric(
                agent_name="coordinator",
                feature="analysis",
                latency_ms=100.0,
                success=True,
                timestamp=(now - timedelta(hours=2)).isoformat(),
            )
            record_ai_call_metric(
                agent_name="coordinator",
                feature="analysis",
                latency_ms=200.0,
                success=True,
                timestamp=(now - timedelta(hours=1)).isoformat(),
            )
            record_ai_call_metric(
                agent_name="coordinator",
                feature="analysis",
                latency_ms=900.0,
                success=False,
                error_type="AIRateLimitError",
                timestamp=(now - timedelta(minutes=30)).isoformat(),
            )

            # Inside 24h window: star_agent (2 failures: timeout + blocked)
            record_ai_call_metric(
                agent_name="star_agent",
                feature="interview",
                latency_ms=300.0,
                success=False,
                outcome="timeout",
                timestamp=(now - timedelta(hours=3)).isoformat(),
            )
            record_ai_call_metric(
                agent_name="star_agent",
                feature="interview",
                latency_ms=500.0,
                success=False,
                outcome="blocked",
                timestamp=(now - timedelta(hours=4)).isoformat(),
            )

            # Outside 24h window (30 hours ago) -> must NOT be counted
            record_ai_call_metric(
                agent_name="coordinator",
                feature="analysis",
                latency_ms=5000.0,
                success=False,
                outcome="timeout",
                timestamp=(now - timedelta(hours=30)).isoformat(),
            )

            agg = get_last_24h_agent_telemetry(hours=24, now_utc=now)
            self.assertEqual(agg["window_hours"], 24)
            self.assertEqual(agg["total_calls"], 5)
            self.assertEqual(agg["error_count"], 3)

            by_agent = {a["agent_name"]: a for a in agg["agents"]}
            coord = by_agent["coordinator"]
            self.assertEqual(coord["total_calls"], 3)
            self.assertEqual(coord["avg_latency_ms"], 400.0)
            self.assertEqual(coord["p95_latency_ms"], 830.0)
            self.assertEqual(coord["error_count"], 1)
            self.assertEqual(coord["outcomes"]["success"], 2)
            self.assertEqual(coord["outcomes"]["rate_limit"], 1)
            self.assertEqual(coord["outcomes"]["timeout"], 0)

            star = by_agent["star_agent"]
            self.assertEqual(star["total_calls"], 2)
            self.assertEqual(star["avg_latency_ms"], 400.0)
            self.assertEqual(star["error_count"], 2)
            self.assertEqual(star["outcomes"]["timeout"], 1)
            self.assertEqual(star["outcomes"]["blocked"], 1)

            # get_ai_metrics_summary also exposes last_24h_agent_telemetry
            summary = get_ai_metrics_summary()
            self.assertIn("last_24h_agent_telemetry", summary)

    def test_admin_endpoint_protection_llm_service_and_template_wiring(self):
        admin_py = (REPO_ROOT / "routes" / "admin.py").read_text(encoding="utf-8")
        llm_service_py = (REPO_ROOT / "utils" / "llm" / "service.py").read_text(encoding="utf-8")
        tpl_html = (REPO_ROOT / "templates" / "admin_ai_metrics.html").read_text(encoding="utf-8")

        self.assertIn("def _is_admin_request_authorized", admin_py)
        self.assertIn('"/api/admin/ai-metrics/last-24h"', admin_py)
        # Verify admin check rejects non-admins with 403 on the 24h endpoint
        fn_block = admin_py[admin_py.index("def api_admin_ai_metrics_last_24h") :]
        self.assertIn("_is_admin_request_authorized()", fn_block)
        self.assertIn("403", fn_block)

        self.assertIn("def _resolve_effective_agent", llm_service_py)
        self.assertIn("normalize_ai_outcome", llm_service_py)
        self.assertIn('id="last24hAgentTelemetryCard"', tpl_html)
        self.assertIn("/api/admin/ai-metrics/last-24h", tpl_html)


if __name__ == "__main__":
    unittest.main()
