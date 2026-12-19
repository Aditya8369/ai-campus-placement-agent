"""
Tests for Issue #2215: 1-Minute Extempore Speaking Practice Mode.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

# Minimal dotenv stub ONLY when running under stripped system Python without python-dotenv
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from db.migrations import run_migrations  # noqa: E402
from db.users import create_user, delete_user_account_and_personal_data  # noqa: E402
from utils.dataset_cache_manager import validate_json_data_files  # noqa: E402
from utils.extempore_practice_service import (  # noqa: E402
    EXTEMPORE_TOPICS_PATH,
    SPEAKING_SECONDS,
    THINKING_SECONDS,
    evaluate_extempore_attempt,
    get_random_extempore_topic,
    get_topics_catalog_summary,
    list_extempore_attempts,
    load_extempore_topics,
)
from utils.input_validator import ValidationError  # noqa: E402
from utils.sri_validator import scan_template_content  # noqa: E402


class TestExtemporeDatasetAndTimers(unittest.TestCase):
    def test_dataset_has_at_least_40_topics_across_4_categories(self) -> None:
        payload = load_extempore_topics(EXTEMPORE_TOPICS_PATH)
        self.assertEqual(payload["thinking_seconds"], 30)
        self.assertEqual(payload["speaking_seconds"], 60)
        self.assertEqual(THINKING_SECONDS, 30)
        self.assertEqual(SPEAKING_SECONDS, 60)

        categories = {c["id"] for c in payload["categories"]}
        self.assertEqual(
            categories,
            {"technology_ai", "workplace_ethics", "society_economy", "personal_leadership"},
        )
        self.assertGreaterEqual(len(payload["topics"]), 40)

        ids = [t["id"] for t in payload["topics"]]
        self.assertEqual(len(ids), len(set(ids)), "Topic IDs must be unique")

    def test_all_json_data_files_valid(self) -> None:
        summary = validate_json_data_files(REPO_ROOT / "data")
        self.assertTrue(summary["valid"], f"Invalid JSON files: {summary['invalid_files']}")

    def test_random_topic_filtering_and_exclusion(self) -> None:
        summary = get_topics_catalog_summary(category="technology_ai")
        self.assertGreaterEqual(summary["total_topics"], 10)
        for topic in summary["topics"]:
            self.assertEqual(topic["category"], "technology_ai")

        first = get_random_extempore_topic(category="workplace_ethics")
        self.assertEqual(first["category"], "workplace_ethics")

        second = get_random_extempore_topic(
            category="workplace_ethics",
            exclude_id=first["id"],
        )
        self.assertEqual(second["category"], "workplace_ethics")
        self.assertNotEqual(second["id"], first["id"])


class TestExtemporeEvaluationAndPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "extempore_test.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        run_migrations(str(self.db_path))

    def tearDown(self) -> None:
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_evaluate_speech_mode_analyzes_structure_fillers_and_pace(self) -> None:
        topic = get_random_extempore_topic(category="technology_ai")
        transcript = (
            "Firstly, AI coding assistants are changing campus preparation. "
            "Um, on one hand they speed up prototyping and, like, help debug faster. "
            "Secondly, students must still understand fundamentals because interviews test reasoning. "
            "For example, verifying edge cases manually remains critical. "
            "In conclusion, balanced adoption builds stronger engineers."
        )
        result = evaluate_extempore_attempt(
            student_id="stu_ext_1",
            topic_id=topic["id"],
            transcript=transcript,
            duration_seconds=30,
            input_mode="speech",
        )
        self.assertEqual(result["input_mode"], "speech")
        self.assertGreater(result["word_count"], 30)
        self.assertGreater(result["words_per_minute"], 0)
        self.assertGreaterEqual(result["filler_count"], 2)
        self.assertIn("um", result["filler_words"])
        self.assertIn("like", result["filler_words"])
        self.assertGreater(result["structure_score"], 50)
        self.assertIn("structure", result["feedback"])
        self.assertIn("filler_words", result["feedback"])
        self.assertIn("pace", result["feedback"])

        attempts = list_extempore_attempts("stu_ext_1")
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["attempt_id"], result["attempt_id"])
        self.assertEqual(attempts[0]["topic_id"], topic["id"])

    def test_evaluate_typed_fallback_mode_and_validation(self) -> None:
        topic = get_random_extempore_topic(category="personal_leadership")
        result = evaluate_extempore_attempt(
            student_id="stu_ext_2",
            topic_id=topic["id"],
            transcript=(
                "Firstly, failure taught me to ask for early feedback during our hackathon project. "
                "Overall, listening closely helped our team recover and ship a clean demo on time."
            ),
            duration_seconds=60,
            input_mode="typed",
        )
        self.assertEqual(result["input_mode"], "typed")
        self.assertGreaterEqual(result["overall_score"], 50)

        with self.assertRaises(ValidationError):
            evaluate_extempore_attempt(
                student_id="stu_ext_2",
                topic_id=topic["id"],
                transcript="too short",
                duration_seconds=60,
            )

        with self.assertRaises(ValidationError):
            evaluate_extempore_attempt(
                student_id="stu_ext_2",
                topic_id=topic["id"],
                transcript="word " * 1000,
                duration_seconds=60,
            )

    def test_account_deletion_cascades_extempore_attempts(self) -> None:
        create_user("stu_ext_del", "Test Student", "extdel@example.com", "hashed_pw")
        topic = get_random_extempore_topic()
        evaluate_extempore_attempt(
            student_id="stu_ext_del",
            topic_id=topic["id"],
            transcript=(
                "Firstly, teamwork in college clubs builds accountability. "
                "Finally, transparent retrospectives prevent recurring misunderstandings."
            ),
            duration_seconds=45,
            input_mode="typed",
        )
        self.assertEqual(len(list_extempore_attempts("stu_ext_del")), 1)
        delete_user_account_and_personal_data("stu_ext_del")
        self.assertEqual(len(list_extempore_attempts("stu_ext_del")), 0)


class TestExtemporeTemplate(unittest.TestCase):
    def test_template_title_timers_controls_fallback_and_sri(self) -> None:
        tpl_path = REPO_ROOT / "templates" / "extempore_practice.html"
        content = tpl_path.read_text(encoding="utf-8")

        self.assertIn("Extempore 1-Minute Speaking Practice –", content)
        self.assertIn("btnExtPause", content)
        self.assertIn("btnExtReset", content)
        self.assertIn("extSpeechFallbackNotice", content)
        self.assertIn("SpeechRecognition", content)
        self.assertIn("webkitSpeechRecognition", content)
        self.assertRegex(content, r"30")
        self.assertRegex(content, r"60")

        issues = scan_template_content(content, str(tpl_path.name))
        self.assertEqual(issues, [], f"SRI issues found: {issues}")


@unittest.skipUnless(_HAS_FLASK, "Flask is not installed in system Python")
class TestExtemporeRoutes(unittest.TestCase):
    def setUp(self) -> None:
        from app import create_app

        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "extempore_routes.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        run_migrations(str(self.db_path))

        self.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_extempore_page_and_api_endpoints(self) -> None:
        with self.client.session_transaction() as sess:
            sess["student_id"] = "stu_route_1"
            sess["user_role"] = "student"

        page_resp = self.client.get("/extempore")
        self.assertEqual(page_resp.status_code, 200)
        self.assertIn(b"Extempore 1-Minute Speaking Practice", page_resp.data)

        topics_resp = self.client.get("/api/extempore/topics")
        self.assertEqual(topics_resp.status_code, 200)
        topics_data = topics_resp.get_json()
        self.assertGreaterEqual(topics_data["total_topics"], 40)

        random_resp = self.client.get("/api/extempore/topic?category=technology_ai")
        self.assertEqual(random_resp.status_code, 200)
        topic = random_resp.get_json()["topic"]
        self.assertEqual(topic["category"], "technology_ai")

        eval_resp = self.client.post(
            "/api/extempore/evaluate",
            json={
                "topic_id": topic["id"],
                "transcript": (
                    "Firstly, artificial intelligence enhances developer productivity. "
                    "In conclusion, continuous learning keeps engineers adaptable."
                ),
                "duration_seconds": 40,
                "input_mode": "typed",
            },
        )
        self.assertEqual(eval_resp.status_code, 200)
        eval_data = eval_resp.get_json()
        self.assertIn("feedback", eval_data["attempt"])

        attempts_resp = self.client.get("/api/extempore/attempts")
        self.assertEqual(attempts_resp.status_code, 200)
        attempts_data = attempts_resp.get_json()
        self.assertEqual(len(attempts_data["attempts"]), 1)


if __name__ == "__main__":
    unittest.main()
