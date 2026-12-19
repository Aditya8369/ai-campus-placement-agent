"""
Tests for Simple English AI Feedback Setting (#1955):
- Per-student & session toggle persistence in SQLite (defaults to disabled/False)
- Applies short sentences, everyday words, and brief technical term explanations
  to resume, interview, and roadmap feedback when enabled
- Leaves default behaviour and cache hashes unchanged when disabled
- Verifies settings UI toggles and API route wiring
"""

import importlib
import os
import re
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _install_missing_optional_stubs() -> None:
    """Install minimal in-memory stubs only when optional third-party packages are absent."""
    if "dotenv" not in sys.modules:
        try:
            importlib.import_module("dotenv")
        except ImportError:
            dotenv_mod = types.ModuleType("dotenv")
            dotenv_mod.load_dotenv = lambda *args, **kwargs: False
            sys.modules["dotenv"] = dotenv_mod

    if "google" not in sys.modules:
        try:
            importlib.import_module("google.genai")
        except ImportError:
            google_mod = types.ModuleType("google")
            genai_mod = types.ModuleType("google.genai")
            genai_types = types.ModuleType("google.genai.types")
            genai_mod.types = genai_types
            google_mod.genai = genai_mod
            sys.modules["google"] = google_mod
            sys.modules["google.genai"] = genai_mod
            sys.modules["google.genai.types"] = genai_types

    if "pydantic" not in sys.modules:
        try:
            importlib.import_module("pydantic")
        except ImportError:
            pyd_mod = types.ModuleType("pydantic")

            class _BaseModel:
                def __init__(self, **data):
                    for k, v in data.items():
                        setattr(self, k, v)

                def model_dump(self):
                    return dict(self.__dict__)

            class _ValidationError(Exception):
                pass

            pyd_mod.BaseModel = _BaseModel
            pyd_mod.Field = lambda default=None, **kwargs: default
            pyd_mod.ValidationError = _ValidationError
            pyd_mod.field_validator = lambda *args, **kwargs: (lambda fn: fn)
            sys.modules["pydantic"] = pyd_mod

    if "PyPDF2" not in sys.modules:
        try:
            importlib.import_module("PyPDF2")
        except ImportError:
            pypdf2_mod = types.ModuleType("PyPDF2")
            pypdf2_mod.__path__ = []
            pypdf2_mod.PdfReader = object
            pypdf2_errors_mod = types.ModuleType("PyPDF2.errors")
            pypdf2_errors_mod.PdfReadError = Exception
            pypdf2_mod.errors = pypdf2_errors_mod
            sys.modules["PyPDF2"] = pypdf2_mod
            sys.modules["PyPDF2.errors"] = pypdf2_errors_mod


def _avg_words_per_sentence(text: str) -> float:
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    if not sentences:
        return 0.0
    return sum(len(s.split()) for s in sentences) / len(sentences)


class TestSimpleEnglishSettingsPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "simple_english_test.db")
        self.conn = sqlite3.connect(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_defaults_to_disabled_and_persists_per_student_and_session(self) -> None:
        from utils.simple_english_settings import (
            SESSION_SIMPLE_ENGLISH_KEY,
            apply_simple_english_instruction,
            get_simple_english_instruction,
            get_simple_english_preference,
            resolve_simple_english_setting,
            set_simple_english_preference,
        )

        # Default is disabled (False)
        self.assertFalse(get_simple_english_preference(student_id="stu_1", conn=self.conn))
        self.assertFalse(get_simple_english_preference(session_store={}, conn=self.conn))
        self.assertEqual(get_simple_english_instruction(False), "")
        self.assertEqual(apply_simple_english_instruction("Base prompt.", False), "Base prompt.")

        # Enable for stu_1 and persist
        session_store = {}
        saved = set_simple_english_preference(
            True,
            student_id="stu_1",
            session_store=session_store,
            conn=self.conn,
        )
        self.assertTrue(saved["simple_english"])
        self.assertTrue(saved["persisted_to_db"])
        self.assertTrue(session_store[SESSION_SIMPLE_ENGLISH_KEY])

        # Re-read from a fresh connection to verify SQLite persistence
        fresh_conn = sqlite3.connect(self.db_path)
        try:
            self.assertTrue(get_simple_english_preference(student_id="stu_1", conn=fresh_conn))
            # Account isolation: stu_2 remains disabled by default
            self.assertFalse(get_simple_english_preference(student_id="stu_2", conn=fresh_conn))
        finally:
            fresh_conn.close()

        # Disable again persists properly
        set_simple_english_preference(False, student_id="stu_1", session_store=session_store, conn=self.conn)
        self.assertFalse(get_simple_english_preference(student_id="stu_1", conn=self.conn))
        self.assertFalse(session_store[SESSION_SIMPLE_ENGLISH_KEY])

        # Session-only persistence when student_id is absent
        anon_session = {}
        anon_saved = set_simple_english_preference("on", student_id=None, session_store=anon_session)
        self.assertTrue(anon_saved["simple_english"])
        self.assertFalse(anon_saved["persisted_to_db"])
        self.assertTrue(get_simple_english_preference(student_id=None, session_store=anon_session))
        self.assertFalse(resolve_simple_english_setting(explicit=False, session_store=anon_session))

    def test_directive_keeps_technical_terms_and_asks_for_short_sentences(self) -> None:
        from utils.simple_english_settings import (
            apply_simple_english_instruction,
            get_simple_english_instruction,
        )

        directive = get_simple_english_instruction(True)
        self.assertIn("short sentences", directive.lower())
        self.assertIn("common, everyday words", directive.lower())
        self.assertIn("technical terms", directive.lower())
        self.assertIn("plain-english explanation", directive.lower())

        combined = apply_simple_english_instruction("Base system prompt.", True)
        self.assertIn("Base system prompt.", combined)
        self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", combined)
        # Idempotent if applied twice
        self.assertEqual(apply_simple_english_instruction(combined, True), combined)


class TestSimpleEnglishInterviewAndRoadmapFeedback(unittest.TestCase):
    def test_answer_feedback_explainer_uses_shorter_sentences_when_enabled(self) -> None:
        from utils.answer_feedback_explainer import build_feedback_explanation

        sample_answer = "We built a caching layer."
        default_out = build_feedback_explanation(
            sample_answer,
            question_type="Behavioral",
            simple_english=False,
        )
        simple_out = build_feedback_explanation(
            sample_answer,
            question_type="Behavioral",
            simple_english=True,
        )

        self.assertIn("action you took", default_out["completeness_note"].lower())
        self.assertIn("STAR (Situation, Task, Action, Result)", simple_out["completeness_note"])
        self.assertLess(
            _avg_words_per_sentence(simple_out["completeness_note"]),
            _avg_words_per_sentence(default_out["completeness_note"]),
        )
        self.assertLess(
            _avg_words_per_sentence(simple_out["example_note"]),
            _avg_words_per_sentence(default_out["example_note"]),
        )

        # Technical answer (>=30 words) keeps technical terms with short plain-English explanations
        long_tech = " ".join(["I looped through each array item and kept a running total using a hash map."] * 3)
        tech_simple = build_feedback_explanation(
            long_tech,
            question_type="Technical",
            simple_english=True,
        )
        self.assertIn("time complexity (how fast the code runs)", tech_simple["completeness_note"])
        self.assertIn("space complexity (how much memory it uses)", tech_simple["completeness_note"])

    def test_roadmap_agent_uses_shorter_sentences_and_explains_terms(self) -> None:
        from agents.roadmap_agent import generate_learning_roadmap

        default_zero = generate_learning_roadmap([], weeks=4, hours_per_week=10, target_role="Backend")
        simple_zero = generate_learning_roadmap(
            [],
            weeks=4,
            hours_per_week=10,
            target_role="Backend",
            simple_english=True,
        )
        self.assertIn("Congratulations!", default_zero["congratulatory_message"])
        self.assertIn("STAR stories (Situation, Task, Action, Result)", simple_zero["congratulatory_message"])
        self.assertIn("system design (how big apps are built)", simple_zero["congratulatory_message"])
        self.assertLess(
            _avg_words_per_sentence(simple_zero["congratulatory_message"]),
            _avg_words_per_sentence(default_zero["congratulatory_message"]),
        )

        default_plan = generate_learning_roadmap(
            ["GraphQL", "Docker", "Kubernetes", "Kafka"],
            weeks=2,
            hours_per_week=10,
            simple_english=False,
        )
        simple_plan = generate_learning_roadmap(
            ["GraphQL", "Docker", "Kubernetes", "Kafka"],
            weeks=2,
            hours_per_week=10,
            simple_english=True,
        )
        self.assertEqual(len(default_plan["plan"]), 2)
        self.assertEqual(len(simple_plan["plan"]), 2)
        self.assertIn("unit tests (small checks for your code)", simple_plan["plan"][0]["practice_task"])
        self.assertIn("APIs (ways apps connect)", " ".join(simple_plan["plan"][0]["topics"]))
        self.assertIn("Deferred beyond", default_plan["deferred_skills"][0]["reason"])
        self.assertIn("Moved to later", simple_plan["deferred_skills"][0]["reason"])


class TestSimpleEnglishLLMPipelines(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _install_missing_optional_stubs()

    def test_analysis_cache_hash_unchanged_when_disabled_and_distinct_when_enabled(self) -> None:
        from utils.analysis_cache import compute_analysis_hash

        h_default = compute_analysis_hash("Python SQL resume", "Backend API JD", "ExampleCorp")
        h_disabled = compute_analysis_hash("Python SQL resume", "Backend API JD", "ExampleCorp", simple_english=False)
        h_enabled = compute_analysis_hash("Python SQL resume", "Backend API JD", "ExampleCorp", simple_english=True)

        self.assertEqual(h_default, h_disabled)
        self.assertNotEqual(h_default, h_enabled)

    def test_coordinator_prompt_and_retry_apply_simple_english_only_when_enabled(self) -> None:
        from agents.coordinator import CoordinatorAgent
        from utils.section_retry import regenerate_failed_section

        agent = CoordinatorAgent()
        opts = {"company_name": "Acme", "target_role": "SDE", "job_description": "Build REST APIs."}

        default_sys, default_prompt = agent._build_coordinator_prompt_parts("Resume text", opts)
        disabled_sys, disabled_prompt = agent._build_coordinator_prompt_parts(
            "Resume text", opts, simple_english=False
        )
        enabled_sys, enabled_prompt = agent._build_coordinator_prompt_parts(
            "Resume text", opts, simple_english=True
        )

        self.assertEqual(default_sys, disabled_sys)
        self.assertEqual(default_prompt, disabled_prompt)
        self.assertEqual(disabled_prompt, enabled_prompt)
        self.assertNotIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", disabled_sys)
        self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", enabled_sys)
        self.assertIn("<untrusted_candidate_resume>", enabled_prompt)
        self.assertNotIn("Resume text", enabled_sys)

        # Verify section retry for resume_analysis & roadmap
        record = {
            "id": "analysis-1955",
            "company_name": "Acme",
            "target_role": "Backend Engineer",
            "job_description": "REST APIs and SQL",
            "resume_text": "Built Flask APIs with SQLite.",
        }
        roadmap_mock = {
            "learning_roadmap": [
                {
                    "week": "Week 1",
                    "estimated_hours": 8,
                    "topics": ["SQL joins (combining tables)"],
                    "coding_practice": ["Write 3 queries"],
                    "mini_projects": ["Build notes app"],
                    "interview_questions": ["What is an index?"],
                    "revision_tasks": ["Review SQL keys"],
                }
            ]
        }

        with patch("utils.section_retry.generate_structured_json", return_value=roadmap_mock) as mock_ai:
            regenerate_failed_section(record, "roadmap", simple_english=False)
            disabled_call_kwargs = mock_ai.call_args.kwargs
            self.assertNotIn(
                "SIMPLE ENGLISH FEEDBACK REQUIREMENT:",
                disabled_call_kwargs.get("system_instruction", ""),
            )

        with patch("utils.section_retry.generate_structured_json", return_value=roadmap_mock) as mock_ai:
            regenerate_failed_section(record, "roadmap", simple_english=True)
            enabled_call_kwargs = mock_ai.call_args.kwargs
            self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", enabled_call_kwargs["system_instruction"])

    def test_interview_agents_apply_simple_english_only_when_enabled(self) -> None:
        from agents.interview_agent import InterviewAgent
        from agents.project_deep_dive_agent import ProjectDeepDiveAgent
        from agents.star_agent import StarEvaluationAgent

        iv_agent = InterviewAgent()
        mock_iv_resp = {
            "confidence_score": 80,
            "communication_score": 82,
            "technical_accuracy": 85,
            "verbal_clarity_score": 80,
            "filler_words_detected": [],
            "filler_word_count": 0,
            "clarity": "Clear answer.",
            "structure": "Good steps.",
            "relevance": "On topic.",
            "tip": "Add one metric.",
            "star_method_analysis": {"used_star": True, "feedback": "Good STAR."},
            "suggestions": ["Use short examples."],
            "feedback": "Good answer. Add numbers next time.",
        }

        with patch("agents.interview_agent.generate_json_response", return_value=mock_iv_resp) as mock_ai:
            iv_agent.evaluate_answer("Technical", "Explain REST API.", "REST uses HTTP methods.", simple_english=False)
            sys_disabled = mock_ai.call_args.kwargs["system_instruction"]
            self.assertNotIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", sys_disabled)

        with patch("agents.interview_agent.generate_json_response", return_value=mock_iv_resp) as mock_ai:
            iv_agent.evaluate_answer("Technical", "Explain REST API.", "REST uses HTTP methods.", simple_english=True)
            sys_enabled = mock_ai.call_args.kwargs["system_instruction"]
            self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", sys_enabled)

        # Empty answer check
        empty_default = iv_agent.evaluate_answer("Behavioral", "Tell me about a bug.", "", simple_english=False)
        empty_simple = iv_agent.evaluate_answer("Behavioral", "Tell me about a bug.", "", simple_english=True)
        self.assertIn("The candidate did not provide an answer.", empty_default["feedback"])
        self.assertIn("STAR (Situation, Task, Action, Result)", empty_simple["structure"])

        # STAR agent check
        star_agent = StarEvaluationAgent()
        long_answer = "In our college project we faced slow queries. My task was to fix latency. I added database indexes and caching. Page load dropped by 40 percent."
        star_mock = {
            "situation": {"present": True, "score": 85, "feedback": "Clear setup.", "suggestion": ""},
            "task": {"present": True, "score": 80, "feedback": "Clear goal.", "suggestion": ""},
            "action": {"present": True, "score": 85, "feedback": "Good steps.", "suggestion": ""},
            "result": {"present": True, "score": 85, "feedback": "Good outcome.", "suggestion": ""},
            "coaching": {"strengths": ["Clear outcome"], "improvements": [], "suggested_star_rewrite": ""},
        }
        with patch("agents.star_agent.generate_json_response", return_value=star_mock) as mock_ai:
            star_agent.evaluate_star("Tell me about latency.", long_answer, simple_english=True)
            self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", mock_ai.call_args.kwargs["system_instruction"])

        # Project deep dive agent check
        pdd_agent = ProjectDeepDiveAgent()
        pdd_mock = {
            "clarity_score": 80,
            "depth_score": 80,
            "consistency_score": 85,
            "overall_score": 82,
            "tip": "Add latency numbers.",
            "feedback": "Good answer.",
        }
        with patch("agents.project_deep_dive_agent.generate_json_response", return_value=pdd_mock) as mock_ai:
            pdd_agent.evaluate_answer(
                {"title": "Cache API", "tech_stack": "Python, Redis"},
                "Why Redis?",
                "Redis stores hot keys in RAM for fast reads.",
                simple_english=True,
            )
            self.assertIn("SIMPLE ENGLISH FEEDBACK REQUIREMENT:", mock_ai.call_args.kwargs["system_instruction"])


class TestSimpleEnglishSettingsUIAndRouteWiring(unittest.TestCase):
    def test_templates_and_routes_expose_toggle_and_wiring(self) -> None:
        profile_html = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        notif_html = (REPO_ROOT / "templates" / "notification_settings.html").read_text(encoding="utf-8")
        panel_html = (REPO_ROOT / "templates" / "_reading_comfort_panel.html").read_text(encoding="utf-8")

        self.assertIn("simpleEnglishProfileToggle", profile_html)
        self.assertIn("/api/settings/simple-english", profile_html)
        self.assertIn('name="simple_english"', notif_html)
        self.assertIn('name="simple_english_field_present"', notif_html)
        self.assertIn("rcPanelSimpleEnglishToggle", panel_html)
        self.assertIn("/api/settings/simple-english", panel_html)

        auth_py = (REPO_ROOT / "routes" / "auth.py").read_text(encoding="utf-8")
        init_py = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")

        self.assertIn("/api/settings/simple-english", auth_py)
        self.assertIn("simple_english_enabled", auth_py)
        self.assertIn("inject_simple_english_setting", init_py)
        self.assertIn("resolve_request_simple_english", analysis_py)
        self.assertIn("resolve_request_simple_english", interview_py)


if __name__ == "__main__":
    unittest.main()
