"""Tests for Issue #2229: 5-Minute Phone Screening Simulation & Quiet-Call Checklist."""

import importlib.util
import sqlite3
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None

from utils.phone_screening_service import (
    MAX_SCREENING_SECONDS,
    PhoneScreeningError,
    evaluate_full_screening,
    evaluate_screening_answer,
    get_screening_progress,
    load_phone_screening_dataset,
    save_checklist_progress,
    save_screening_session_result,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_temp_conn_ctx(db_file: Path):
    @contextmanager
    def _temp_conn():
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    return _temp_conn


class TestPhoneScreening2229(unittest.TestCase):
    def test_dataset_has_6_to_8_questions_under_5_minutes_and_quiet_checklist(self):
        ds = load_phone_screening_dataset()
        questions = ds["questions"]
        self.assertGreaterEqual(len(questions), 6)
        self.assertLessEqual(len(questions), 8)
        self.assertLessEqual(ds["max_duration_seconds"], MAX_SCREENING_SECONDS)

        combined_topics = " ".join(
            f"{q.get('topic', '')} {q.get('recruiter_prompt', '')}".lower() for q in questions
        )
        for keyword in ("available", "notice", "relocat", "expectation"):
            self.assertIn(keyword, combined_topics)

        self.assertGreaterEqual(len(ds["quiet_call_checklist"]), 5)

    def test_evaluates_clarity_brevity_and_professionalism_for_text_and_voice(self):
        strong = evaluate_screening_answer(
            "ps_availability",
            "I am available to join full-time starting June 15 right after my final university exams finish, with no competing commitments.",
            duration_seconds=28,
            mode="voice",
        )
        self.assertEqual(strong["mode"], "voice")
        self.assertGreaterEqual(strong["clarity_score"], 8)
        self.assertGreaterEqual(strong["brevity_score"], 8)
        self.assertGreaterEqual(strong["professionalism_score"], 9)

        weak_slang = evaluate_screening_answer(
            "ps_location",
            "yeah sure bro idk tbh whatever you wanna do is chill lol",
            mode="text",
        )
        self.assertLess(weak_slang["clarity_score"], strong["clarity_score"])
        self.assertLess(weak_slang["professionalism_score"], 6)
        self.assertIn("slang", weak_slang["professionalism_feedback"].lower())

        long_rambling = evaluate_screening_answer(
            "ps_intro",
            " ".join(["Currently studying computer science"] * 30),
            mode="text",
        )
        self.assertLess(long_rambling["brevity_score"], 6)
        self.assertIn("too long", long_rambling["brevity_feedback"].lower())

        full_report = evaluate_full_screening(
            [
                {"question_id": "ps_intro", "answer_text": "I am a final year CS student focused on Python APIs and internships.", "mode": "voice", "duration_seconds": 30},
                {"question_id": "ps_availability", "answer_text": "I am available starting June 15 full-time after final exams.", "mode": "text"},
                {"question_id": "ps_notice", "answer_text": "As a fresher, I have zero notice period and can submit my university NOC in three days.", "mode": "text"},
            ],
            total_elapsed_seconds=245,
        )
        self.assertTrue(full_report["within_five_minutes"])
        self.assertEqual(full_report["modes_used"], ["text", "voice"])
        self.assertGreater(full_report["overall_score"], 0)

        slow_report = evaluate_full_screening(
            [{"question_id": "ps_availability", "answer_text": "Available in June.", "mode": "text"}],
            total_elapsed_seconds=340,
        )
        self.assertFalse(slow_report["within_five_minutes"])
        self.assertTrue(any("Pacing" in imp for imp in slow_report["improvements"]))

        with self.assertRaises(PhoneScreeningError):
            evaluate_screening_answer("unknown_question", "Hello")

    def test_quiet_call_checklist_persistence_in_sqlite_and_guest_session(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "screening_progress.db"
            conn_ctx = _make_temp_conn_ctx(db_file)

            with patch("utils.phone_screening_service.get_db_connection", side_effect=conn_ctx):
                initial = get_screening_progress(student_id="stu_2229")
                self.assertEqual(initial["checked_count"], 0)
                self.assertFalse(initial["checklist_ready"])

                updated = save_checklist_progress(
                    ["qc_quiet_room", "qc_dnd_devices", "bogus_id"],
                    student_id="stu_2229",
                )
                self.assertEqual(updated["checked_count"], 2)
                self.assertEqual(updated["checked_ids"], ["qc_dnd_devices", "qc_quiet_room"])

                save_screening_session_result({"overall_score": 8.7}, student_id="stu_2229")
                reloaded = get_screening_progress(student_id="stu_2229")
                self.assertEqual(reloaded["checked_count"], 2)
                self.assertEqual(reloaded["last_session"]["overall_score"], 8.7)

                # Different student remains isolated
                other = get_screening_progress(student_id="stu_other")
                self.assertEqual(other["checked_count"], 0)

        # Guest session dict fallback
        guest_session = {}
        save_checklist_progress(["qc_quiet_room"], session_store=guest_session)
        guest_state = get_screening_progress(session_store=guest_session)
        self.assertEqual(guest_state["checked_ids"], ["qc_quiet_room"])

    def test_template_blueprint_and_js_include_modes_timer_and_canonical_title(self):
        html = (REPO_ROOT / "templates" / "phone_screening.html").read_text(encoding="utf-8")
        self.assertIn("5-Minute Phone Screening Simulator – AI Campus Placement Agent", html)
        self.assertIn('id="btnModeText"', html)
        self.assertIn('id="btnModeVoice"', html)
        self.assertIn("quiet-call-check", html)
        self.assertIn("05:00", html)
        self.assertIn("js/phone_screening.js", html)

        js = (REPO_ROOT / "static" / "js" / "phone_screening.js").read_text(encoding="utf-8")
        self.assertIn("window.SpeechRecognition || window.webkitSpeechRecognition", js)
        self.assertIn("/api/phone-screening/checklist", js)
        self.assertIn("/api/phone-screening/complete", js)
        self.assertIn("MAX_SECONDS = 300", js)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("phone_screening_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask is required for route integration tests")
    def test_phone_screening_flask_endpoints(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "flask_screening.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False

            with patch("utils.phone_screening_service.get_db_connection", side_effect=conn_ctx):
                client = app.test_client()
                self.assertEqual(client.get("/phone-screening").status_code, 200)

                chk_res = client.post(
                    "/api/phone-screening/checklist",
                    json={"checked_ids": ["qc_quiet_room", "qc_dnd_devices"]},
                )
                self.assertEqual(chk_res.status_code, 200)
                self.assertEqual(chk_res.get_json()["checked_count"], 2)

                state_res = client.get("/api/phone-screening/state")
                self.assertEqual(state_res.status_code, 200)
                self.assertEqual(state_res.get_json()["checked_count"], 2)

                done_res = client.post(
                    "/api/phone-screening/complete",
                    json={
                        "total_elapsed_seconds": 190,
                        "answers": [
                            {
                                "question_id": "ps_availability",
                                "answer_text": "Available starting June 15 right after university exams.",
                                "mode": "voice",
                                "duration_seconds": 25,
                            }
                        ],
                    },
                )
                self.assertEqual(done_res.status_code, 200)
                rep = done_res.get_json()["report"]
                self.assertTrue(rep["within_five_minutes"])
                self.assertIn("clarity_score", rep)
                self.assertIn("brevity_score", rep)
                self.assertIn("professionalism_score", rep)


if __name__ == "__main__":
    unittest.main()
