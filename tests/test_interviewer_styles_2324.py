"""
Tests for Interviewer Styles (#2324).
====================================
Covers:
- Pre-session interviewer style selection and UI controls.
- Prompt construction across every registered style (tone, follow-up depth, pace,
  interruption cues, and respectful/appropriate guardrails).
- InterviewAgent prompt building and mocked evaluation behavior across all styles.
- Storing interviewer style in SQLite `interviews.interviewer_style` with session retrieval,
  history analytics (`style_comparison`), session comparison (`compare_interview_sessions`),
  and personal data export.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import config
from agents.interview_agent import InterviewAgent
from db.analyses import save_analysis
from db.connection import get_connection as get_db_connection
from db.interviews import (
    create_interview_session,
    get_interview_session,
    get_student_interview_history,
    get_student_interview_performance_analytics,
    save_interview_session,
    update_interview_session,
)
from db.migrations import init_db, run_migrations
from utils.interview_session_comparator import compare_interview_sessions
from utils.interviewer_style_service import (
    RESPECTFUL_INTERVIEW_GUARDRAIL,
    apply_interviewer_style_to_questions,
    build_style_evaluation_prompt,
    build_style_followup_prompt,
    build_style_prompt_bundle,
    build_style_system_instruction,
    format_prompt_for_style,
    get_available_styles,
    get_respectful_conduct_guideline,
    get_style_config,
    normalize_style_id,
)
from utils.student_data_exporter import build_student_data_export_manifest

_HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestInterviewerStylePromptConstruction(unittest.TestCase):
    """Validates style definitions and prompt construction for every interviewer style."""

    def test_styles_have_distinct_tone_followup_depth_and_pace(self) -> None:
        styles = get_available_styles()
        style_ids = [s["id"] for s in styles]
        self.assertEqual(
            style_ids,
            ["friendly", "technical", "rapid_fire", "pressure", "panel"],
        )

        # Each style must explicitly define distinct tone, follow_up_depth, and pace
        tones = {s["tone"] for s in styles}
        depths = {s["follow_up_depth"] for s in styles}
        paces = {s["pace"] for s in styles}
        self.assertEqual(len(tones), len(styles))
        self.assertEqual(len(depths), len(styles))
        self.assertEqual(len(paces), len(styles))

        # Aliases normalize safely including pressure & legacy aliases
        self.assertEqual(normalize_style_id("pressure_challenge"), "pressure")
        self.assertEqual(normalize_style_id("stress"), "pressure")
        self.assertEqual(normalize_style_id("strict_technical"), "technical")
        self.assertEqual(normalize_style_id("rapid-fire"), "rapid_fire")
        self.assertEqual(normalize_style_id("unknown-style"), "friendly")

        # Interruption/time-box cues present for pressure & rapid-fire only
        self.assertTrue(get_style_config("rapid_fire")["allows_interruptions"])
        self.assertTrue(get_style_config("pressure")["allows_interruptions"])
        self.assertFalse(get_style_config("friendly")["allows_interruptions"])
        self.assertIsNotNone(get_style_config("pressure")["interruption_cue"])

    def test_prompt_construction_for_each_style_includes_tone_depth_pace_and_respect(self) -> None:
        agent = InterviewAgent()
        seen_sys_prompts = set()
        seen_eval_prompts = set()
        seen_followup_prompts = set()

        for style in get_available_styles():
            sid = style["id"]
            sys_instr = build_style_system_instruction("Base interviewer prompt.", sid)
            eval_prompt = build_style_evaluation_prompt(
                "Evaluate answer.", sid, question_type="System Design"
            )
            bundle = build_style_prompt_bundle(
                sid,
                base_system_instruction="Base system",
                base_user_prompt="Base user",
                question_type="Technical",
            )
            followup_bundle = build_style_followup_prompt(
                question="How would you design a distributed rate limiter?",
                candidate_answer="I would use Redis sorted sets with sliding windows.",
                style_id=sid,
            )
            agent_prompts = agent.build_evaluation_prompts(
                question_type="Technical",
                question="Explain database indexing.",
                answer="B-trees keep keys sorted for logarithmic lookup.",
                interviewer_style=sid,
            )

            # Distinct prompt output per style
            seen_sys_prompts.add(sys_instr)
            seen_eval_prompts.add(eval_prompt)
            seen_followup_prompts.add(followup_bundle["user_prompt"])

            # Respectful & appropriate conduct enforced for ALL styles (even high-pressure)
            self.assertIn("respectful", sys_instr.lower())
            self.assertIn("discriminatory", sys_instr.lower())
            self.assertIn(get_respectful_conduct_guideline(), sys_instr)
            self.assertIn(RESPECTFUL_INTERVIEW_GUARDRAIL, followup_bundle["system_instruction"])
            self.assertIn(style["name"], agent_prompts["prompt"])
            self.assertIn(style["tone"], agent_prompts["system_instruction"])
            self.assertIn(style["follow_up_depth"], agent_prompts["system_instruction"])
            self.assertIn(style["pace"], agent_prompts["system_instruction"])
            self.assertEqual(bundle["style_id"], sid)
            self.assertEqual(bundle["recommended_seconds"], style["recommended_seconds"])

            # Style framing preserves legacy compatibility + pressure framing
            framed = format_prompt_for_style("Explain caching", sid)
            self.assertIn("Explain caching", framed)

            if style["allows_interruptions"]:
                self.assertIn("interruption", followup_bundle["system_instruction"].lower())

        n_styles = len(get_available_styles())
        self.assertEqual(len(seen_sys_prompts), n_styles)
        self.assertEqual(len(seen_eval_prompts), n_styles)
        self.assertEqual(len(seen_followup_prompts), n_styles)

    def test_interview_agent_evaluate_answer_uses_style_prompts_and_preserves_scoring(self) -> None:
        captured = []

        def fake_gemini(system_instruction: str, prompt: str, feature: str):
            captured.append({"sys": system_instruction, "prompt": prompt, "feature": feature})
            return {
                "confidence_score": 82,
                "communication_score": 84,
                "technical_accuracy": 88,
                "verbal_clarity_score": 80,
                "filler_words_detected": [],
                "filler_word_count": 0,
                "clarity": "Clear and structured.",
                "structure": "Good progression.",
                "relevance": "On topic.",
                "tip": "Add concrete SLA numbers.",
                "probing_follow_up": "What breaks first if Redis loses primary node connectivity?",
                "suggestions": ["Quantify tail latency targets."],
                "feedback": "Strong reasoning.",
            }

        agent = InterviewAgent()
        with mock.patch("agents.interview_agent.generate_json_response", side_effect=fake_gemini):
            eval_friendly = agent.evaluate_answer(
                question_type="Technical",
                question="Explain consistent hashing.",
                answer="Consistent hashing maps keys and nodes onto a ring.",
                interviewer_style="friendly",
            )
            eval_pressure = agent.evaluate_answer(
                question_type="Technical",
                question="Explain consistent hashing.",
                answer="Consistent hashing maps keys and nodes onto a ring.",
                interviewer_style="pressure",
            )

        self.assertIn("[Interviewer Style: Friendly HR]", captured[0]["prompt"])
        self.assertIn("Interviewer Persona: Friendly HR", captured[0]["sys"])
        self.assertIsNone(eval_friendly["probing_follow_up"])

        self.assertIn("[Interviewer Style: Pressure Challenge]", captured[1]["prompt"])
        self.assertIn("Interviewer Persona: Pressure Challenge", captured[1]["sys"])
        self.assertIn("Redis", eval_pressure["probing_follow_up"])
        self.assertEqual(eval_pressure["interviewer_style"], "pressure")
        self.assertEqual(eval_pressure["interviewer_style_pace"], "intense")
        self.assertEqual(eval_pressure["interviewer_style_follow_up_depth"], "stress_test")
        # Numerical score scale remains consistent across styles
        self.assertEqual(eval_pressure["technical_accuracy"], eval_friendly["technical_accuracy"])


class TestInterviewerStylePersistenceAndComparison(unittest.TestCase):
    """Verifies style is persisted on session records and surfaced in analytics & comparisons."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db = config.DATABASE_PATH
        self._orig_base = config.BASE_DIR
        config.DATABASE_PATH = os.path.join(self._tmpdir.name, "test_styles_2324.db")
        config.BASE_DIR = self._tmpdir.name
        run_migrations()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db
        config.BASE_DIR = self._orig_base
        self._tmpdir.cleanup()

    def test_session_stores_style_in_db_analytics_comparison_and_export(self) -> None:
        save_analysis(
            analysis_id="ana_style_1",
            resume_filename="resume.pdf",
            company_name="Stripe",
            job_description="Backend Engineer",
            results_dict={"match_score": 85},
            student_id="student_s1",
        )
        save_analysis(
            analysis_id="ana_style_2",
            resume_filename="resume.pdf",
            company_name="Stripe",
            job_description="Backend Engineer",
            results_dict={"match_score": 85},
            student_id="student_s1",
        )

        q_friendly = apply_interviewer_style_to_questions(
            [{"index": 0, "type": "Technical", "question": "Explain idempotency keys."}],
            "friendly",
        )
        q_pressure = apply_interviewer_style_to_questions(
            [{"index": 0, "type": "Technical", "question": "Explain idempotency keys."}],
            "pressure",
        )

        create_interview_session("sess_friendly", "ana_style_1", q_friendly, interviewer_style="friendly")
        create_interview_session("sess_pressure", "ana_style_2", q_pressure, interviewer_style="pressure")

        update_interview_session(
            "sess_friendly",
            current_question_index=0,
            answers_list=[
                {
                    "question_index": 0,
                    "type": "Technical",
                    "question": "Explain idempotency keys.",
                    "answer": "Keys prevent duplicate charges.",
                    "interviewer_style": "friendly",
                    "evaluation": {"score": 78, "technical_accuracy": 78},
                }
            ],
            completed=True,
        )
        update_interview_session(
            "sess_pressure",
            current_question_index=0,
            answers_list=[
                {
                    "question_index": 0,
                    "type": "Technical",
                    "question": "Explain idempotency keys.",
                    "answer": "Keys stored atomically with TTL prevent duplicate mutations on retry.",
                    "interviewer_style": "pressure",
                    "evaluation": {"score": 88, "technical_accuracy": 88},
                }
            ],
            completed=True,
        )

        # Direct column stored & retrieved via get_interview_session
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT interviewer_style FROM interviews WHERE id = ?", ("sess_pressure",)
            ).fetchone()
            self.assertEqual(row["interviewer_style"], "pressure")

        loaded = get_interview_session("sess_pressure")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["interviewer_style"], "pressure")
        self.assertEqual(loaded["interviewer_style_name"], "Pressure Challenge")
        self.assertEqual(loaded["interviewer_style_pace"], "intense")

        # History & per-style analytics comparison
        history = get_student_interview_history("student_s1")
        styles_in_history = {h["session_id"]: h["interviewer_style"] for h in history}
        self.assertEqual(styles_in_history["sess_friendly"], "friendly")
        self.assertEqual(styles_in_history["sess_pressure"], "pressure")

        analytics = get_student_interview_performance_analytics("student_s1")
        comp_by_style = {item["style_id"]: item for item in analytics["style_comparison"]}
        self.assertEqual(comp_by_style["friendly"]["average_score"], 78.0)
        self.assertEqual(comp_by_style["pressure"]["average_score"], 88.0)

        # Session comparison surfaces style transition and comparison insights
        comparison = compare_interview_sessions(["sess_friendly", "sess_pressure"], "student_s1")
        self.assertTrue(comparison["success"])
        summary = comparison["comparison_summary"]
        self.assertTrue(summary["styles_differ"])
        self.assertEqual(summary["baseline_style"], "friendly")
        self.assertEqual(summary["latest_style"], "pressure")
        self.assertIn("Friendly HR", summary["style_transition"])
        self.assertIn("Pressure Challenge", summary["style_transition"])

        # Personal data export preserves interviewer_style
        manifest = build_student_data_export_manifest("student_s1")
        exported_styles = {m["id"]: m["interviewer_style"] for m in manifest["mock_interviews"]}
        self.assertEqual(exported_styles["sess_pressure"], "pressure")

        # Also validate save_interview_session stores explicit interviewer_style
        save_interview_session(
            session_id="sess_saved_api",
            student_id="student_s1",
            company_name="Vercel",
            role_title="Platform Engineer",
            interview_type="Technical",
            overall_score=84.0,
            interviewer_style="rapid_fire",
        )
        saved_loaded = get_interview_session("sess_saved_api")
        self.assertEqual(saved_loaded["interviewer_style"], "rapid_fire")


class TestInterviewerStyleTemplatesAndRoutes(unittest.TestCase):
    """Validates pre-session selector templates and Flask routes when available."""

    def test_templates_contain_pre_session_selector_and_style_comparison_ui(self) -> None:
        root = Path(__file__).resolve().parent.parent
        dashboard_html = (root / "templates" / "dashboard.html").read_text(encoding="utf-8")
        interview_html = (root / "templates" / "interview.html").read_text(encoding="utf-8")
        history_html = (root / "templates" / "interview_history.html").read_text(encoding="utf-8")
        compare_html = (root / "templates" / "interview_compare.html").read_text(encoding="utf-8")

        self.assertIn("dashboardInterviewerStyleSelect", dashboard_html)
        self.assertIn("btnDashboardStartMockInterview", dashboard_html)
        self.assertIn('value="pressure"', dashboard_html)

        self.assertIn("interviewerStyleBrief", interview_html)
        self.assertIn("style_meta.follow_up_depth_label", interview_html)
        self.assertIn("style_meta.pace_label", interview_html)

        self.assertIn("interviewerStyleComparisonCard", history_html)
        self.assertIn("analytics.style_comparison", history_html)

        self.assertIn("styleComparisonBanner", compare_html)
        self.assertNotIn("li.innerHTML", compare_html)

    @unittest.skipUnless(_HAS_FLASK, "Flask is not installed in system Python")
    def test_flask_pre_session_selection_and_styles_endpoint(self) -> None:
        from app import app

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_db, orig_base = config.DATABASE_PATH, config.BASE_DIR
            config.DATABASE_PATH = os.path.join(tmpdir, "flask_2324.db")
            config.BASE_DIR = tmpdir
            try:
                init_db()
                save_analysis(
                    analysis_id="ana_route_2324",
                    resume_filename="resume.pdf",
                    company_name="Cloudflare",
                    job_description="Systems Engineer",
                    results_dict={
                        "match_score": 82,
                        "interview_questions": {
                            "technical": ["Explain Anycast routing."],
                            "hr": ["Why Cloudflare?"],
                            "behavioral": ["Tell me about an outage you resolved."],
                        },
                    },
                    student_id="default_student",
                )
                app.config["TESTING"] = True
                app.config["ENFORCE_LOGIN_IN_TESTS"] = False
                with app.test_client() as client:
                    styles_resp = client.get("/api/interview/interviewer-styles")
                    self.assertEqual(styles_resp.status_code, 200)
                    payload = json.loads(styles_resp.data)
                    self.assertIn("pressure", {s["id"] for s in payload["styles"]})

                    resp = client.get("/interview/ana_route_2324?style=pressure")
                    self.assertEqual(resp.status_code, 200)
                    self.assertIn(b"Pressure Challenge", resp.data)

                sess = get_interview_session("ana_route_2324_pressure")
                self.assertIsNotNone(sess)
                self.assertEqual(sess["interviewer_style"], "pressure")
            finally:
                config.DATABASE_PATH = orig_db
                config.BASE_DIR = orig_base


if __name__ == "__main__":
    unittest.main()
