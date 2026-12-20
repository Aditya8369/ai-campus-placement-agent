"""
Tests for Issue #2315: Stateless 2-Minute Pre-Interview Guided Breathing Reset & Checklist.
"""

import sys
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        _mod = types.ModuleType("dotenv")
        _mod.load_dotenv = lambda *a, **k: False
        sys.modules["dotenv"] = _mod

from utils.calm_reset_service import (  # noqa: E402
    CALM_RESET_DURATION_SECONDS,
    get_calm_reset_config,
)

try:
    import flask as _flask  # noqa: F401
    from app import app as flask_app

    _HAS_FLASK_APP = True
except (ImportError, SyntaxError):
    flask_app = None
    _HAS_FLASK_APP = False


class TestPreInterviewCalmReset2315(unittest.TestCase):
    def test_two_minute_breathing_config_and_four_item_checklist(self) -> None:
        cfg = get_calm_reset_config()
        self.assertEqual(cfg["duration_seconds"], CALM_RESET_DURATION_SECONDS)
        self.assertEqual(cfg["duration_seconds"], 120)
        self.assertEqual(cfg["cycle_seconds"] * cfg["cycles"], 120)

        labels = [p["short_label"] for p in cfg["phases"]]
        self.assertEqual(labels, ["Inhale", "Hold", "Exhale", "Rest"])
        for phase in cfg["phases"]:
            self.assertTrue(phase["instruction"].strip())

        checklist_ids = {item["id"] for item in cfg["checklist"]}
        self.assertEqual(checklist_ids, {"documents", "water", "internet", "first_answer"})
        self.assertGreaterEqual(len(cfg["first_answer_prompts"]), 3)

    def test_template_and_js_controls_reduced_motion_and_screen_reader_text(self) -> None:
        html = (REPO_ROOT / "templates" / "calm_reset.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "calm_reset.js").read_text(encoding="utf-8")

        # Start, pause, reset controls & animation orb
        self.assertIn('id="btnCalmStart"', html)
        self.assertIn('id="btnCalmPause"', html)
        self.assertIn('id="btnCalmReset"', html)
        self.assertIn('id="calmBreathingOrb"', html)
        self.assertIn("2:00", html)

        # Reduced-motion support in CSS & JS
        self.assertIn("@media (prefers-reduced-motion: reduce)", html)
        self.assertIn('data-reduced-motion="true"', html)
        self.assertIn("(prefers-reduced-motion: reduce)", js)
        self.assertIn("function pauseBreathing", js)
        self.assertIn("function resetBreathing", js)

        # Screen-reader live region and progress bar
        self.assertIn('id="calmScreenReaderLive"', html)
        self.assertIn('aria-live="polite"', html)
        self.assertIn('role="progressbar"', html)

    def test_strictly_stateless_no_data_stored(self) -> None:
        svc_src = (REPO_ROOT / "utils" / "calm_reset_service.py").read_text(encoding="utf-8")
        html = (REPO_ROOT / "templates" / "calm_reset.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "calm_reset.js").read_text(encoding="utf-8")

        for forbidden in ("localStorage", "sessionStorage", "document.cookie", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(forbidden, js, f"Client JS must not store or send data ({forbidden})")
            self.assertNotIn(forbidden, html, f"Template must not store or send data ({forbidden})")

        self.assertNotIn("<form", html.lower())
        for db_token in ("sqlite3", "get_connection", "flask_session", "INSERT INTO"):
            self.assertNotIn(db_token, svc_src)

    def test_route_and_navigation_wiring(self) -> None:
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        interview_html = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        routine_html = (REPO_ROOT / "templates" / "pre_interview_routine.html").read_text(encoding="utf-8")

        self.assertIn('"/interview/calm-reset"', interview_py)
        self.assertIn('"calm_reset_view"', routes_init)
        self.assertIn('href="/interview/calm-reset"', interview_html)
        self.assertIn('href="/interview/calm-reset"', routine_html)

    @unittest.skipUnless(_HAS_FLASK_APP, "Flask runtime not installed in system Python")
    def test_calm_reset_route_renders_without_setting_session_data(self) -> None:
        flask_app.config["TESTING"] = True
        with flask_app.test_client() as client:
            resp = client.get("/interview/calm-reset")
            self.assertEqual(resp.status_code, 200)
            body = resp.get_data(as_text=True)
            self.assertIn("2-Minute Pre-Interview Calm Reset", body)
            self.assertIn("No data is stored", body)


if __name__ == "__main__":
    unittest.main()
