"""
Tests for Multi-Section Company-Pattern Mock Online Assessments (#1217).
Covers pattern configuration, question bank assembly without answer leakage,
navigation/pause rules, timer/submission scoring, private per-user storage,
migration idempotency, template rendering, and Flask endpoints.
"""

import json
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal dotenv stub when running outside full virtualenv
if "dotenv" not in sys.modules:
    _dotenv = types.ModuleType("dotenv")
    _dotenv.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv

try:
    import flask  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

from db.migrations import _migration_022_mock_assessment_attempts
from utils.mock_assessment_service import (
    COMPANY_ASSESSMENT_PATTERNS,
    get_mock_assessment_attempt,
    list_assessment_patterns,
    list_user_mock_assessments,
    resolve_assessment_pattern,
    start_mock_assessment,
    submit_mock_assessment,
    validate_section_navigation,
)


def _create_temp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return path, conn


class TestMockAssessmentPatternsAndRules(unittest.TestCase):
    def test_all_registered_patterns_expose_timers_and_rules(self):
        patterns = list_assessment_patterns()
        by_id = {p["pattern_id"]: p for p in patterns}

        self.assertSetEqual(
            set(by_id.keys()),
            {"generic_oa", "tcs", "amazon", "google", "infosys", "accenture"},
        )
        # Strict OA patterns disable pause & back navigation
        for strict_id in ("tcs", "amazon", "google"):
            self.assertFalse(by_id[strict_id]["allow_pause"])
            self.assertFalse(by_id[strict_id]["allow_back_navigation"])

        # Practice-friendly OA patterns allow pausing & section switching
        for flex_id in ("generic_oa", "infosys"):
            self.assertTrue(by_id[flex_id]["allow_pause"])
            self.assertTrue(by_id[flex_id]["allow_back_navigation"])

        # Hybrid Accenture pattern allows pause but locks closed sections
        self.assertTrue(by_id["accenture"]["allow_pause"])
        self.assertFalse(by_id["accenture"]["allow_back_navigation"])

        for pat in patterns:
            self.assertGreater(pat["section_count"], 1)
            self.assertEqual(
                pat["total_questions"],
                sum(s["question_count"] for s in pat["sections"]),
            )
            self.assertEqual(
                pat["total_duration_seconds"],
                sum(s["duration_seconds"] for s in pat["sections"]),
            )

    def test_company_resolution_and_custom_fallback(self):
        self.assertEqual(resolve_assessment_pattern(company_name="Amazon")["pattern_id"], "amazon")
        self.assertEqual(resolve_assessment_pattern(company_name="TCS")["pattern_id"], "tcs")
        custom = resolve_assessment_pattern(company_name="Zoho")
        self.assertEqual(custom["company_name"], "Zoho")
        self.assertIn("Zoho", custom["title"])
        self.assertEqual(custom["pattern_id"], "generic_oa")

    def test_validate_section_navigation_rules(self):
        # Closed section 0 cannot be re-entered when allow_back_navigation=False
        ok, reason = validate_section_navigation(
            current_index=1,
            target_index=0,
            closed_indices={0},
            allow_back_navigation=False,
            total_sections=3,
        )
        self.assertFalse(ok)
        self.assertIn("closed", reason.lower())

        # Forward to unclosed section 2 is permitted even when back nav is False
        ok, _ = validate_section_navigation(
            current_index=1,
            target_index=2,
            closed_indices={0},
            allow_back_navigation=False,
            total_sections=3,
        )
        self.assertTrue(ok)

        # Returning to closed section 0 is permitted when allow_back_navigation=True
        ok, _ = validate_section_navigation(
            current_index=1,
            target_index=0,
            closed_indices={0},
            allow_back_navigation=True,
            total_sections=3,
        )
        self.assertTrue(ok)

        # Out-of-bounds indices are always rejected
        ok, _ = validate_section_navigation(0, 5, set(), True, 3)
        self.assertFalse(ok)


class TestMockAssessmentLifecycleAndPrivacy(unittest.TestCase):
    def setUp(self):
        self.db_path, self.conn = _create_temp_db()
        _migration_022_mock_assessment_attempts(self.conn)

    def tearDown(self):
        self.conn.close()
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_migration_022_is_idempotent(self):
        # Running migration twice must not fail
        _migration_022_mock_assessment_attempts(self.conn)
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='mock_assessment_attempts'"
        ).fetchall()
        self.assertEqual(len(rows), 1)

    def test_start_strips_answers_and_submit_scores_per_section(self):
        started = start_mock_assessment(
            "student_alice",
            pattern_id="tcs",
            conn=self.conn,
            seed=42,
        )
        self.assertEqual(started["pattern_id"], "tcs")
        self.assertFalse(started["allow_pause"])
        self.assertFalse(started["allow_back_navigation"])
        self.assertEqual(len(started["sections"]), 4)

        # Verify no answer keys or explanations leak at start time
        for sec in started["sections"]:
            self.assertGreater(len(sec["questions"]), 0)
            for q in sec["questions"]:
                self.assertNotIn("correct_index", q)
                self.assertNotIn("explanation", q)

        # Read expected correct indices from the banks to verify exact scoring
        with open(PROJECT_ROOT / "data" / "aptitude_questions.json", "r", encoding="utf-8") as fh:
            apt_data = {q["id"]: q["correct_index"] for q in json.load(fh)["questions"]}
        with open(PROJECT_ROOT / "data" / "skill_verification_quizzes.json", "r", encoding="utf-8") as fh:
            skill_data = {}
            for sk in json.load(fh)["skills"]:
                for q in sk["questions"]:
                    skill_data[q["id"]] = q["correct_index"]
        bank_answers = {**apt_data, **skill_data}

        # Answer section 0 100% right, section 1 0% right, leave remaining half-timed
        submissions = {}
        for idx, sec in enumerate(started["sections"]):
            sec_answers = {}
            for q in sec["questions"]:
                corr = bank_answers[q["id"]]
                if idx == 0:
                    sec_answers[q["id"]] = corr
                elif idx == 1:
                    sec_answers[q["id"]] = (corr + 1) % len(q["options"])
            submissions[sec["section_id"]] = {
                "answers": sec_answers,
                "time_used_seconds": 120 + idx * 10,
                "closed_reason": "timeout" if idx == len(started["sections"]) - 1 else "manual_close",
            }

        res = submit_mock_assessment(
            "student_alice",
            started["assessment_id"],
            section_submissions=submissions,
            conn=self.conn,
        )
        self.assertEqual(res["status"], "submitted")
        sec0 = res["section_summary"][0]
        sec1 = res["section_summary"][1]
        self.assertEqual(sec0["correct"], sec0["total"])
        self.assertEqual(sec0["accuracy_pct"], 100.0)
        self.assertEqual(sec0["time_used_seconds"], 120)
        self.assertEqual(sec1["correct"], 0)
        self.assertEqual(sec1["accuracy_pct"], 0.0)
        self.assertEqual(res["section_summary"][-1]["closed_reason"], "timeout")
        self.assertEqual(
            res["total_time_used_seconds"],
            sum(s["time_used_seconds"] for s in res["section_summary"]),
        )

        # Duplicate submission is rejected
        with self.assertRaises(ValueError):
            submit_mock_assessment(
                "student_alice",
                started["assessment_id"],
                section_submissions=submissions,
                conn=self.conn,
            )

    def test_private_per_user_isolation(self):
        alice_exam = start_mock_assessment("alice", pattern_id="amazon", conn=self.conn, seed=7)
        bob_exam = start_mock_assessment("bob", pattern_id="infosys", conn=self.conn, seed=9)

        # Unsubmitted in-progress exams do not show in completed history
        self.assertEqual(list_user_mock_assessments("alice", conn=self.conn), [])

        # Bob cannot submit or inspect Alice's assessment
        with self.assertRaises(PermissionError):
            submit_mock_assessment(
                "bob",
                alice_exam["assessment_id"],
                section_submissions={},
                conn=self.conn,
            )
        with self.assertRaises(PermissionError):
            get_mock_assessment_attempt("bob", alice_exam["assessment_id"], conn=self.conn)

        submit_mock_assessment(
            "alice",
            alice_exam["assessment_id"],
            section_submissions={"dsa": {"answers": {}, "time_used_seconds": 95, "closed_reason": "timeout"}},
            conn=self.conn,
        )
        submit_mock_assessment(
            "bob",
            bob_exam["assessment_id"],
            section_submissions={"quantitative": {"answers": {}, "time_used_seconds": 60, "closed_reason": "submitted"}},
            conn=self.conn,
        )

        alice_history = list_user_mock_assessments("alice", conn=self.conn)
        bob_history = list_user_mock_assessments("bob", conn=self.conn)
        self.assertEqual(len(alice_history), 1)
        self.assertEqual(alice_history[0]["assessment_id"], alice_exam["assessment_id"])
        self.assertEqual(len(bob_history), 1)
        self.assertEqual(bob_history[0]["assessment_id"], bob_exam["assessment_id"])

        # Alice reads her own detail cleanly, still blocked from Bob's
        detail = get_mock_assessment_attempt("alice", alice_exam["assessment_id"], conn=self.conn)
        self.assertEqual(detail["company_name"], "Amazon")
        with self.assertRaises(PermissionError):
            get_mock_assessment_attempt("alice", bob_exam["assessment_id"], conn=self.conn)


class TestMockAssessmentUIAndJS(unittest.TestCase):
    def test_client_state_machine_defines_timers_pause_and_storage(self):
        js_path = PROJECT_ROOT / "static" / "js" / "mock_assessment.js"
        content = js_path.read_text(encoding="utf-8")
        for symbol in (
            "createSessionState",
            "togglePause",
            "canNavigateToSection",
            "navigateToSection",
            "closeCurrentSection",
            "tickTimer",
            "buildSubmissionPayload",
            "sessionStorage",
            "auto_submit",
        ):
            self.assertIn(symbol, content)

    def test_template_renders_controls_and_nav_links(self):
        env = Environment(loader=FileSystemLoader(str(PROJECT_ROOT / "templates")))
        env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}/{kw.get('filename', '')}"
        env.globals["request"] = types.SimpleNamespace(path="/mock-assessment")
        env.globals["csrf_token"] = lambda: "test-csrf-token"
        tpl = env.get_template("mock_assessment.html")
        patterns = list_assessment_patterns()
        html = tpl.render(
            patterns=patterns,
            patterns_json=json.dumps(patterns),
            history=[],
            is_authenticated=True,
            selected_pattern="tcs",
            selected_company="",
        )
        soup = BeautifulSoup(html, "html.parser")
        self.assertIsNotNone(soup.find(id="patternSelect"))
        self.assertIsNotNone(soup.find(id="startMockAssessmentBtn"))
        self.assertIsNotNone(soup.find(id="pauseExamBtn"))
        self.assertIsNotNone(soup.find(id="sectionTimerBadge"))
        self.assertIsNotNone(soup.find(id="sectionNavList"))
        self.assertIsNotNone(soup.find(id="submitExamBtn"))
        self.assertIsNotNone(soup.find("script", attrs={"src": "/static/js/mock_assessment.js"}))

        trainer_html = (PROJECT_ROOT / "templates" / "aptitude_trainer.html").read_text(encoding="utf-8")
        self.assertIn('href="/mock-assessment"', trainer_html)

        index_html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/mock-assessment"', index_html)


@unittest.skipUnless(HAS_FLASK, "Flask not installed in offline test environment")
class TestMockAssessmentFlaskRoutes(unittest.TestCase):
    def setUp(self):
        from app import create_app

        self.db_path, conn = _create_temp_db()
        _migration_022_mock_assessment_attempts(conn)
        conn.close()

        self.app = create_app({"TESTING": True, "ENFORCE_LOGIN_IN_TESTS": True, "DATABASE": self.db_path})
        self.client = self.app.test_client()

    def tearDown(self):
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def test_requires_auth_and_isolates_user_routes(self):
        unauth = self.client.post("/api/mock-assessment/start", json={"pattern_id": "tcs"})
        self.assertEqual(unauth.status_code, 401)

        with self.client.session_transaction() as sess:
            sess["user_id"] = "user_one"

        start_resp = self.client.post("/api/mock-assessment/start", json={"pattern_id": "tcs"})
        self.assertEqual(start_resp.status_code, 201)
        aid = start_resp.get_json()["assessment"]["assessment_id"]

        # Forged student_id query parameter is rejected
        forged = self.client.get("/api/mock-assessment/history?student_id=user_two")
        self.assertEqual(forged.status_code, 403)

        submit_resp = self.client.post(
            "/api/mock-assessment/submit",
            json={"assessment_id": aid, "section_submissions": {}},
        )
        self.assertEqual(submit_resp.status_code, 200)

        with self.client.session_transaction() as sess:
            sess["user_id"] = "user_two"

        other_detail = self.client.get(f"/api/mock-assessment/attempts/{aid}")
        self.assertEqual(other_detail.status_code, 403)


if __name__ == "__main__":
    unittest.main()
