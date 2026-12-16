"""Tests for Issue #1942: async 30s/90s recorded interview rehearsal workspace."""

import unittest
from pathlib import Path

from utils.async_video_rehearsal import (
    ANSWER_RECORD_SECONDS,
    MAX_RETAKES_PER_QUESTION,
    PREP_COUNTDOWN_SECONDS,
    UPLOAD_RECORDINGS_TO_SERVER,
    get_async_rehearsal_config,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestAsyncVideoRehearsal(unittest.TestCase):
    def test_rehearsal_config_defaults_and_timers(self):
        cfg = get_async_rehearsal_config()
        self.assertEqual(cfg["prep_seconds"], 30)
        self.assertEqual(PREP_COUNTDOWN_SECONDS, 30)
        self.assertEqual(cfg["answer_seconds"], 90)
        self.assertEqual(ANSWER_RECORD_SECONDS, 90)
        self.assertEqual(cfg["max_retakes_per_question"], 1)
        self.assertEqual(MAX_RETAKES_PER_QUESTION, 1)
        self.assertFalse(cfg["upload_to_server"])
        self.assertFalse(UPLOAD_RECORDINGS_TO_SERVER)
        self.assertGreaterEqual(len(cfg["questions"]), 4)
        self.assertGreaterEqual(len(cfg["self_review_checklist"]), 4)

    def test_js_enforces_auto_timers_single_retake_and_no_server_upload(self):
        js_src = (REPO_ROOT / "static" / "js" / "async_video_rehearsal.js").read_text(encoding="utf-8")

        # Prep (30s) transitions automatically into Recording (90s), which stops automatically
        self.assertIn("function beginPrepPhase", js_src)
        self.assertIn("beginRecordingPhase();", js_src)
        self.assertIn("function stopRecordingPhase", js_src)
        self.assertIn("mediaRecorder.stop()", js_src)

        # Single retake cap enforced per question
        self.assertIn("retakesByQuestion", js_src)
        self.assertIn("if (used >= MAX_RETAKES)", js_src)

        # Browser-only storage: zero network upload calls
        self.assertIn("var UPLOAD_TO_SERVER = false;", js_src)
        self.assertNotIn("fetch(", js_src)
        self.assertNotIn("XMLHttpRequest", js_src)
        self.assertNotIn("sendBeacon", js_src)

        # Permission denial handling
        self.assertIn("NotAllowedError", js_src)
        self.assertIn("PermissionDeniedError", js_src)
        self.assertIn("NotFoundError", js_src)
        self.assertIn("showPermissionAlert", js_src)

    def test_template_routes_and_navigation_wiring(self):
        tpl_src = (REPO_ROOT / "templates" / "async_video_rehearsal.html").read_text(encoding="utf-8")
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        interview_html = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")

        self.assertIn('id="prepCountdownValue"', tpl_src)
        self.assertIn('id="recordCountdownValue"', tpl_src)
        self.assertIn('id="btnRetakeQuestion"', tpl_src)
        self.assertIn('id="mediaPermissionAlert"', tpl_src)
        self.assertIn('id="selfReviewSection"', tpl_src)
        self.assertIn('id="localOnlyPrivacyNotice"', tpl_src)

        self.assertIn('"/interview/async-rehearsal"', interview_py)
        self.assertIn('"/api/interview/async-rehearsal/config"', interview_py)
        self.assertIn('"async_rehearsal_view"', routes_init)
        self.assertIn("/interview/async-rehearsal", index_html)
        self.assertIn("/interview/async-rehearsal", interview_html)


if __name__ == "__main__":
    unittest.main()
