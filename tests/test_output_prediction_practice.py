"""
Unit and integration tests for Code Reading & Output Prediction Practice (#1224).
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without python-dotenv.
if "dotenv" not in sys.modules:
    try:
        import dotenv  # type: ignore  # noqa: F401
    except ImportError:
        stub_dotenv = types.ModuleType("dotenv")
        stub_dotenv.load_dotenv = lambda *args, **kwargs: False
        sys.modules["dotenv"] = stub_dotenv

try:
    import flask  # type: ignore  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

try:
    import jinja2  # type: ignore
    from bs4 import BeautifulSoup  # type: ignore
    HAS_TEMPLATE_DEPS = True
except ImportError:
    HAS_TEMPLATE_DEPS = False

from db.migrations import _migration_022_output_prediction_practice
from utils.output_prediction_service import (
    ALLOWED_DIFFICULTIES,
    ALLOWED_LANGUAGES,
    ALLOWED_TOPICS,
    DEFAULT_BANK_PATH,
    DEFAULT_SCHEMA_PATH,
    evaluate_submission,
    get_topic_accuracy_stats,
    list_questions,
    record_attempt_and_score,
    validate_output_prediction_bank_data,
    validate_output_prediction_bank_file,
)


class TestOutputPredictionQuestionBankSchema(unittest.TestCase):
    """Validates question bank schema compliance and coverage."""

    def test_default_question_bank_passes_strict_schema_validation(self) -> None:
        result = validate_output_prediction_bank_file(
            data_path=DEFAULT_BANK_PATH,
            schema_path=DEFAULT_SCHEMA_PATH,
        )
        self.assertTrue(result["valid"], f"Schema validation failed: {result['errors']}")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["topic_count"], 4)
        self.assertGreaterEqual(result["question_count"], 12)

    def test_bank_covers_all_languages_topics_and_difficulties(self) -> None:
        all_questions = list_questions(include_answers=True)
        langs = {q["language"] for q in all_questions}
        topics = {q["topic"] for q in all_questions}
        diffs = {q["difficulty"] for q in all_questions}
        self.assertEqual(langs, set(ALLOWED_LANGUAGES))
        self.assertEqual(topics, set(ALLOWED_TOPICS))
        self.assertEqual(diffs, set(ALLOWED_DIFFICULTIES))

    def test_validator_rejects_mismatched_expected_output_and_duplicate_ids(self) -> None:
        with open(DEFAULT_BANK_PATH, "r", encoding="utf-8") as fh:
            bank = json.load(fh)

        bank["questions"][0]["expected_output"] = "WRONG_VALUE"
        bank["questions"][1]["id"] = bank["questions"][0]["id"]
        result = validate_output_prediction_bank_data(bank)
        self.assertFalse(result["valid"])
        joined = "\n".join(result["errors"])
        self.assertIn("expected_output must match options[correct_option_index]", joined)
        self.assertIn("Duplicate question id", joined)


class TestOutputPredictionEvaluationAndPersistence(unittest.TestCase):
    """Tests serving by filters, non-execution grading, explanations, and saved topic accuracy."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "output_pred_test.db")
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        cur = self.conn.cursor()
        _migration_022_output_prediction_practice(cur)
        # Verify idempotency of migration 022
        _migration_022_output_prediction_practice(cur)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_questions_filtered_by_language_topic_and_difficulty_without_leaking_answers(self) -> None:
        c_pointers = list_questions(language="c", topic="pointers")
        self.assertGreaterEqual(len(c_pointers), 1)
        for q in c_pointers:
            self.assertEqual(q["language"], "c")
            self.assertEqual(q["topic"], "pointers")
            self.assertNotIn("expected_output", q)
            self.assertNotIn("accepted_answers", q)
            self.assertNotIn("correct_option_index", q)
            self.assertNotIn("explanation", q)

        hard_items = list_questions(difficulty="hard")
        self.assertGreaterEqual(len(hard_items), 1)
        self.assertTrue(all(q["difficulty"] == "hard" for q in hard_items))

    def test_service_never_imports_code_execution_primitives(self) -> None:
        service_src = (PROJECT_ROOT / "utils" / "output_prediction_service.py").read_text(encoding="utf-8")
        self.assertNotIn("subprocess", service_src)
        self.assertNotIn("eval(", service_src)
        self.assertNotIn("exec(", service_src)

    def test_scoring_supports_option_and_typed_answers_with_explanations(self) -> None:
        # Option-based evaluation
        mcq_result = evaluate_submission("c-pointers-offset-easy", selected_option_index=2)
        self.assertTrue(mcq_result["is_correct"])
        self.assertEqual(mcq_result["expected_output"], "20 40")
        self.assertIn("arr[1]", mcq_result["explanation"])

        # Typed-answer evaluation using alternate accepted spacing/punctuation
        typed_result = evaluate_submission("c-pointers-offset-easy", typed_answer="  20, 40  ")
        self.assertTrue(typed_result["is_correct"])

        wrong_result = evaluate_submission("py-operators-equality-identity-hard", typed_answer="True True")
        self.assertFalse(wrong_result["is_correct"])
        self.assertEqual(wrong_result["expected_output"], "True False")
        self.assertTrue(len(wrong_result["explanation"]) >= 15)

    def test_accuracy_by_topic_saved_per_user(self) -> None:
        # Student A: 1 correct + 1 incorrect in pointers, 1 correct in loops
        record_attempt_and_score("student_a", "c-pointers-offset-easy", selected_option_index=2, conn=self.conn)
        record_attempt_and_score("student_a", "c-pointers-diff-medium", selected_option_index=1, conn=self.conn)
        record_attempt_and_score("student_a", "c-loops-even-sum-easy", typed_answer="6", conn=self.conn)

        # Student B: 1 incorrect in loops
        record_attempt_and_score("student_b", "java-loops-continue-easy", typed_answer="999", conn=self.conn)

        stats_a = get_topic_accuracy_stats("student_a", conn=self.conn)
        by_topic_a = {item["topic"]: item for item in stats_a["topics"]}
        self.assertEqual(stats_a["total_attempts"], 3)
        self.assertEqual(stats_a["total_correct"], 2)
        self.assertEqual(by_topic_a["pointers"]["attempts"], 2)
        self.assertEqual(by_topic_a["pointers"]["correct"], 1)
        self.assertEqual(by_topic_a["pointers"]["accuracy_pct"], 50.0)
        self.assertEqual(by_topic_a["loops"]["attempts"], 1)
        self.assertEqual(by_topic_a["loops"]["correct"], 1)
        self.assertEqual(by_topic_a["loops"]["accuracy_pct"], 100.0)

        stats_b = get_topic_accuracy_stats("student_b", conn=self.conn)
        by_topic_b = {item["topic"]: item for item in stats_b["topics"]}
        self.assertEqual(stats_b["total_attempts"], 1)
        self.assertEqual(by_topic_b["loops"]["accuracy_pct"], 0.0)
        self.assertEqual(by_topic_b["pointers"]["attempts"], 0)


@unittest.skipUnless(HAS_TEMPLATE_DEPS, "jinja2 and bs4 required for template check")
class TestOutputPredictionTemplate(unittest.TestCase):
    """Validates HTML structure of the output prediction template."""

    def test_template_body_contains_required_controls(self) -> None:
        raw_html = (PROJECT_ROOT / "templates" / "output_prediction_practice.html").read_text(encoding="utf-8")
        content_start = raw_html.index("{% block content %}") + len("{% block content %}")
        content_end = raw_html.index("{% endblock %}", content_start)
        snippet = raw_html[content_start:content_end]

        sample_questions = list_questions(language="python")
        sample_stats = {
            "overall_accuracy_pct": 75.0,
            "total_correct": 3,
            "total_attempts": 4,
            "topics": [
                {"topic": t, "label": t.title(), "attempts": 1, "correct": 1, "accuracy_pct": 100.0}
                for t in ALLOWED_TOPICS
            ],
        }
        env = jinja2.Environment(autoescape=True)
        rendered = env.from_string(snippet).render(
            languages=[{"id": lang, "label": lang.title()} for lang in ALLOWED_LANGUAGES],
            topics=[{"id": t, "label": t.title()} for t in ALLOWED_TOPICS],
            difficulties=list(ALLOWED_DIFFICULTIES),
            selected_language="all",
            selected_topic="all",
            selected_difficulty="all",
            initial_questions_json=json.dumps(sample_questions),
            stats=sample_stats,
        )
        soup = BeautifulSoup(rendered, "html.parser")
        self.assertIsNotNone(soup.find(id="topicAccuracyCard"))
        self.assertIsNotNone(soup.find(id="filterLanguage"))
        self.assertIsNotNone(soup.find(id="filterTopic"))
        self.assertIsNotNone(soup.find(id="filterDifficulty"))
        self.assertIsNotNone(soup.find(id="typedOutputInput"))
        self.assertIsNotNone(soup.find(id="answerFeedbackBox"))


@unittest.skipUnless(HAS_FLASK, "Flask is required for route integration tests")
class TestOutputPredictionRoutes(unittest.TestCase):
    """Tests Flask API routes for filtering, submitting, and reading saved topic stats."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "output_pred_routes.db")

        import utils.database as db_mod
        from routes.coding_practice import coding_practice_bp

        self._orig_db_path = db_mod.DATABASE_PATH
        db_mod.DATABASE_PATH = self.db_path
        db_mod.init_database()

        self.app = flask.Flask(__name__)
        self.app.secret_key = "test-secret"
        self.app.register_blueprint(coding_practice_bp)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        import utils.database as db_mod
        db_mod.DATABASE_PATH = self._orig_db_path
        self._tmpdir.cleanup()

    def test_questions_submit_and_stats_endpoints(self) -> None:
        q_resp = self.client.get("/api/coding-practice/output-prediction/questions?language=c&topic=loops")
        self.assertEqual(q_resp.status_code, 200)
        q_data = q_resp.get_json()
        self.assertTrue(q_data["success"])
        self.assertGreaterEqual(q_data["count"], 1)

        s_resp = self.client.post(
            "/api/coding-practice/output-prediction/submit",
            json={"question_id": "c-loops-even-sum-easy", "typed_answer": "6"},
        )
        self.assertEqual(s_resp.status_code, 200)
        s_data = s_resp.get_json()
        self.assertTrue(s_data["is_correct"])
        self.assertTrue(s_data["explanation"])

        stats_resp = self.client.get("/api/coding-practice/output-prediction/stats")
        self.assertEqual(stats_resp.status_code, 200)
        stats_data = stats_resp.get_json()
        self.assertEqual(stats_data["total_attempts"], 1)
        self.assertEqual(stats_data["total_correct"], 1)


if __name__ == "__main__":
    unittest.main()
