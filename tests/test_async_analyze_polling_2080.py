"""Tests for async /analyze job queue, status polling, stages, TTL, and owner scoping (#2080)."""

import importlib.util
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal stubs only when running under stripped system Python without Flask/dotenv
try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

if not HAS_FLASK:
    flask_stub = types.ModuleType("flask")
    flask_stub.request = types.SimpleNamespace(remote_addr="127.0.0.1", path="/")
    flask_stub.jsonify = lambda *a, **kw: (a, kw)
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: "/"
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = flask_stub

try:
    import flask_limiter as _fl  # noqa: F401
except ImportError:
    fl_stub = types.ModuleType("flask_limiter")

    class _DummyLimiter:
        def __init__(self, *a, **kw):
            pass

        def limit(self, *a, **kw):
            return lambda fn: fn

        def exempt(self, fn):
            return fn

        def init_app(self, app):
            pass

    fl_stub.Limiter = _DummyLimiter
    sys.modules["flask_limiter"] = fl_stub
    fl_util_stub = types.ModuleType("flask_limiter.util")
    fl_util_stub.get_remote_address = lambda: "127.0.0.1"
    sys.modules["flask_limiter.util"] = fl_util_stub

import config  # noqa: E402
from utils.async_pipeline import (  # noqa: E402
    _run_analysis_pipeline,
    can_access_analysis_task,
    cancel_analysis_task,
    cleanup_expired_analysis_tasks,
    create_analysis_task,
    get_analysis_task,
    resolve_pipeline_stage,
)


class TestAsyncAnalyzePolling2080(unittest.TestCase):
    def test_stages_and_job_id_fields(self):
        self.assertEqual(resolve_pipeline_stage("step1", "in_progress"), "extracting")
        self.assertEqual(resolve_pipeline_stage("step2", "in_progress"), "extracting")
        self.assertEqual(resolve_pipeline_stage("step3", "in_progress"), "analysing")
        self.assertEqual(resolve_pipeline_stage("step4", "in_progress"), "analysing")
        self.assertEqual(resolve_pipeline_stage("step5", "in_progress"), "building report")
        self.assertEqual(resolve_pipeline_stage("step6", "in_progress"), "building report")
        self.assertEqual(resolve_pipeline_stage("completed", "completed"), "completed")
        self.assertEqual(resolve_pipeline_stage("error", "error"), "failed")
        self.assertEqual(resolve_pipeline_stage("cancelled", "cancelled"), "cancelled")

        task = create_analysis_task("Acme", "resume.pdf", student_id="alice", ttl_seconds=60)
        payload = task.to_dict()
        self.assertEqual(payload["job_id"], task.task_id)
        self.assertEqual(payload["task_id"], task.task_id)
        self.assertEqual(payload["stage"], "extracting")
        self.assertIn("expires_at", payload)

    def test_job_results_expire_after_ttl_and_are_owner_scoped(self):
        task = create_analysis_task("Stripe", "cv.pdf", student_id="alice", ttl_seconds=10)
        self.assertTrue(can_access_analysis_task(task, "alice"))
        self.assertFalse(can_access_analysis_task(task, "bob"))
        self.assertFalse(can_access_analysis_task(task, None))

        # Cannot cancel another user's job
        ok_other, msg_other = cancel_analysis_task(task.task_id, student_id="bob")
        self.assertFalse(ok_other)
        self.assertIn("unauthorized", msg_other.lower())

        # Force expiration
        with task._lock:
            task.expires_at = time.time() - 5

        self.assertIsNone(get_analysis_task(task.task_id))
        self.assertIsNone(get_analysis_task("unknown-job-id-9999"))
        cleanup_expired_analysis_tasks()

    def test_pipeline_success_failure_and_cancellation(self):
        # 1. Success flow
        t_ok = create_analysis_task("Google", "resume.pdf", student_id="alice")
        coordinator_ok = MagicMock()
        coordinator_ok.analyze.return_value = {"resume_analysis": {"ats_score": 88}}
        saved_records = []

        _run_analysis_pipeline(
            task=t_ok,
            coordinator_agent=coordinator_ok,
            save_analysis_func=lambda **kw: saved_records.append(kw),
            resume_text="Python developer with Flask and SQL experience.",
            job_description="Software Engineer",
            company_name="Google",
            resume_filename="resume.pdf",
            analysis_id="aid-success-1",
            student_id="alice",
        )
        ok_dict = t_ok.to_dict()
        self.assertEqual(ok_dict["status"], "completed")
        self.assertEqual(ok_dict["stage"], "completed")
        self.assertEqual(ok_dict["analysis_id"], "aid-success-1")
        self.assertEqual(ok_dict["redirect_url"], "/dashboard/aid-success-1")
        self.assertEqual(len(saved_records), 1)

        stages_seen = {m.get("stage") for m in ok_dict["milestones"]}
        self.assertTrue({"extracting", "analysing", "building report", "completed"}.issubset(stages_seen))

        # 2. Failure flow
        t_fail = create_analysis_task("Meta", "resume.pdf", student_id="alice")
        coordinator_fail = MagicMock()
        coordinator_fail.analyze.side_effect = RuntimeError("Upstream model failure")
        with patch("utils.gemini.format_ai_error_for_user", return_value="Service temporarily busy."), patch(
            "utils.gemini.scrub_api_key", side_effect=lambda x: x
        ), patch("utils.gemini.create_safe_fallback_analysis_payload", return_value={}):
            _run_analysis_pipeline(
                task=t_fail,
                coordinator_agent=coordinator_fail,
                save_analysis_func=lambda **kw: None,
                resume_text="Backend engineer",
                job_description="SWE",
                company_name="Meta",
                resume_filename="resume.pdf",
                analysis_id="aid-fail-1",
                student_id="alice",
            )
        fail_dict = t_fail.to_dict()
        self.assertEqual(fail_dict["status"], "error")
        self.assertEqual(fail_dict["stage"], "failed")
        self.assertTrue(fail_dict["error_message"])

        # 3. Cancellation flow
        t_cancel = create_analysis_task("Amazon", "resume.pdf", student_id="alice")
        started = threading.Event()
        release = threading.Event()

        def slow_analyze(**kwargs):
            started.set()
            release.wait(timeout=2.0)
            return {"resume_analysis": {"ats_score": 70}}

        coordinator_cancel = MagicMock()
        coordinator_cancel.analyze.side_effect = slow_analyze
        saved_cancelled = []

        worker = threading.Thread(
            target=_run_analysis_pipeline,
            kwargs=dict(
                task=t_cancel,
                coordinator_agent=coordinator_cancel,
                save_analysis_func=lambda **kw: saved_cancelled.append(kw),
                resume_text="Cloud engineer",
                job_description="SDE",
                company_name="Amazon",
                resume_filename="resume.pdf",
                analysis_id="aid-cancel-1",
                student_id="alice",
            ),
        )
        worker.start()
        self.assertTrue(started.wait(timeout=2.0))
        ok_cancel, _ = cancel_analysis_task(t_cancel.task_id, student_id="alice")
        self.assertTrue(ok_cancel)
        release.set()
        worker.join(timeout=2.0)

        cancel_dict = t_cancel.to_dict()
        self.assertEqual(cancel_dict["status"], "cancelled")
        self.assertEqual(cancel_dict["stage"], "cancelled")
        self.assertEqual(saved_cancelled, [])

    def test_frontend_ui_shows_stages_cancel_and_polls_analyze_status(self):
        html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-stage-pill="extracting"', html)
        self.assertIn('data-stage-pill="analysing"', html)
        self.assertIn('data-stage-pill="building report"', html)
        self.assertIn('id="btnCancelAnalysis"', html)

        js_mod = (PROJECT_ROOT / "static" / "js" / "modules" / "analysis.js").read_text(encoding="utf-8")
        self.assertIn('fetch("/analyze?async=true"', js_mod)
        self.assertIn("data.job_id || data.task_id", js_mod)
        self.assertIn("startPolling(statusUrl", js_mod)

        js_legacy = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")
        self.assertIn('fetch("/analyze?async=true"', js_legacy)
        self.assertIn("startPolling(statusUrl", js_legacy)

    @unittest.skipUnless(HAS_FLASK, "Flask runtime required for HTTP /analyze polling integration tests")
    def test_http_analyze_polling_unknown_and_cross_user_isolation(self):
        from app import create_app

        app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False, "ENFORCE_LOGIN_IN_TESTS": False})
        client_a = app.test_client()
        client_b = app.test_client()

        with client_a.session_transaction() as sess:
            sess["user_id"] = "student_alice_2080"
        with client_b.session_transaction() as sess:
            sess["user_id"] = "student_bob_2080"

        # Unknown job ID returns 404
        unknown_resp = client_a.get("/api/analysis/status/nonexistent-job-2080")
        self.assertEqual(unknown_resp.status_code, 404)

        with patch("routes.analysis.start_async_analysis"):
            post_resp = client_a.post(
                "/analyze?async=true",
                data={
                    "resume_text": "Python Flask Docker Kubernetes PostgreSQL engineer with testing skills. " * 4,
                    "job_description": "Backend Engineer requiring Python and Flask.",
                    "company": "Google",
                    "privacy_consent": "true",
                },
            )
        self.assertEqual(post_resp.status_code, 202)
        start_data = post_resp.get_json()
        job_id = start_data["job_id"]
        self.assertTrue(job_id)
        self.assertEqual(start_data["status_url"], f"/api/analysis/status/{job_id}")

        # Owner can poll
        poll_a = client_a.get(start_data["status_url"])
        self.assertEqual(poll_a.status_code, 200)
        self.assertEqual(poll_a.get_json()["job_id"], job_id)

        # Other user cannot poll or cancel
        poll_b = client_b.get(start_data["status_url"])
        self.assertEqual(poll_b.status_code, 403)
        cancel_b = client_b.post(start_data["cancel_url"])
        self.assertEqual(cancel_b.status_code, 403)

        # Owner can cancel
        cancel_a = client_a.post(start_data["cancel_url"])
        self.assertEqual(cancel_a.status_code, 200)
        poll_after_cancel = client_a.get(start_data["status_url"])
        self.assertEqual(poll_after_cancel.get_json()["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
