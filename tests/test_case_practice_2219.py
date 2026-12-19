"""
Tests for Consulting & Analytics Case / Guesstimate Practice Mode (#2219).

Verifies:
1. At least 15 curated cases with difficulty tags are loaded and validated.
2. Public case list never leaks `sample_framework` prior to submission.
3. Both AI evaluation (mocked) and deterministic fallback return explicit
   feedback on Structure, Assumptions, and Arithmetic, revealing the
   `sample_framework` only after submission.
4. Existing mock interview modes remain unchanged.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

from utils.case_practice_service import (  # noqa: E402
    CASE_STUDIES_PATH,
    VALID_DIFFICULTIES,
    evaluate_case_submission,
    get_case_practice_summary,
    get_public_cases_list,
    load_case_studies,
)
from utils.dataset_cache_manager import validate_json_data_files  # noqa: E402
from utils.input_validator import ValidationError  # noqa: E402
from utils.sri_validator import scan_template_content  # noqa: E402


class TestCasePracticeService2219(unittest.TestCase):
    def test_at_least_15_cases_with_difficulty_tags_and_valid_data_dir(self) -> None:
        cases = load_case_studies(CASE_STUDIES_PATH)
        self.assertGreaterEqual(len(cases), 15)

        summary = get_case_practice_summary()
        self.assertGreaterEqual(summary["total_cases"], 15)
        for diff in VALID_DIFFICULTIES:
            self.assertGreaterEqual(summary["difficulties"][diff], 4)

        data_check = validate_json_data_files(PROJECT_ROOT / "data", raise_on_error=False)
        self.assertTrue(data_check["valid"], f"Invalid JSON data files: {data_check.get('invalid_files')}")

    def test_public_cases_withhold_sample_framework_before_submission(self) -> None:
        all_public = get_public_cases_list()
        self.assertGreaterEqual(len(all_public), 15)
        for item in all_public:
            self.assertIn(item["difficulty"], VALID_DIFFICULTIES)
            self.assertNotIn("sample_framework", item)
            self.assertTrue(item["clarifying_prompts"])

        adv_public = get_public_cases_list(difficulty="Advanced")
        self.assertGreaterEqual(len(adv_public), 4)
        self.assertTrue(all(c["difficulty"] == "Advanced" for c in adv_public))

    def test_evaluation_comments_on_structure_assumptions_arithmetic_and_reveals_framework_post_submit(self) -> None:
        # Invalid short submissions rejected cleanly without revealing sample_framework
        with self.assertRaises(ValidationError):
            evaluate_case_submission(
                case_id="case_01",
                clarifying_questions="Cafe only",
                framework_structure="short",
                assumptions_and_math="100",
            )

        # Fallback evaluation path (when AI helper is absent/mocked to raise)
        with patch("utils.gemini.generate_json_response", side_effect=RuntimeError("offline")):
            res = evaluate_case_submission(
                case_id="case_01",
                clarifying_questions="Confirm metro area population ~13M and exclude home coffee.",
                framework_structure="Segment population into working professionals, students, and others -> multiply daily cafe probability.",
                assumptions_and_math="Assume 4M professionals * 15% = 600k, students 150k, others 200k. Total 950k * 1.2 * 0.85 = 969,000 cups. Sanity check: ~5,000 cafes * 200 cups = 1M.",
            )

        self.assertTrue(res["is_fallback"])
        self.assertIn("structure", res["feedback"])
        self.assertIn("assumptions", res["feedback"])
        self.assertIn("arithmetic", res["feedback"])
        self.assertTrue(res["feedback"]["structure"])
        self.assertTrue(res["feedback"]["assumptions"])
        self.assertTrue(res["feedback"]["arithmetic"])
        self.assertIn("sample_framework", res)
        self.assertTrue(res["sample_framework"]["issue_tree"])

        # AI evaluation path (mocked generate_json_response)
        mocked_ai = {
            "overall_score": 88,
            "scores": {"structure": 90, "assumptions": 86, "arithmetic": 88},
            "feedback": {
                "structure": "Clean MECE segmentation separating office workers and students.",
                "assumptions": "Sound 15% adoption estimate backed by urban cafe density.",
                "arithmetic": "Accurate step-by-step multiplication yielding ~970k cups.",
            },
            "summary": "Strong market-sizing walkthrough.",
            "strengths": ["Clear segmentation"],
            "improvements": ["Note tourist footfall"],
        }
        with patch("utils.gemini.generate_json_response", return_value=mocked_ai):
            ai_res = evaluate_case_submission(
                case_id="case_01",
                clarifying_questions="Exclude ceramic dine-in mugs and home coffee.",
                framework_structure="Top-down population segmentation across commuters, students, residents.",
                assumptions_and_math="Assume 15% buyer rate, 950k buyers * 1.2 cups * 85% disposable = 969k.",
            )
        self.assertFalse(ai_res["is_fallback"])
        self.assertEqual(ai_res["overall_score"], 88)
        self.assertEqual(ai_res["feedback"]["structure"], mocked_ai["feedback"]["structure"])
        self.assertEqual(ai_res["feedback"]["assumptions"], mocked_ai["feedback"]["assumptions"])
        self.assertEqual(ai_res["feedback"]["arithmetic"], mocked_ai["feedback"]["arithmetic"])
        self.assertIn("sample_framework", ai_res)

    def test_template_title_sri_and_existing_mock_interview_untouched(self) -> None:
        html_text = (PROJECT_ROOT / "templates" / "case_practice.html").read_text(encoding="utf-8")
        self.assertIn("Case &amp; Guesstimate Practice –", html_text)
        self.assertIn("/api/case-practice/evaluate", html_text)
        self.assertIn("Sample Framework", html_text)
        # Ensure raw JSON embedded in template never dumps sample_framework prior to submission
        self.assertNotIn("sample_math", (PROJECT_ROOT / "routes" / "practice.py").read_text(encoding="utf-8"))
        self.assertEqual(scan_template_content(html_text, "case_practice.html"), [])

        # Mock interview routes remain untouched
        interview_py = (PROJECT_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        self.assertIn('round_map = {"hr": "HR", "technical": "Technical", "behavioral": "Behavioral"}', interview_py)


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP case practice tests")
class TestCasePracticeHTTP2219(unittest.TestCase):
    def setUp(self) -> None:
        import config
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "case_http_test.db"
        config.DATABASE_PATH = str(self._db_path)
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))
        self.client = app.test_client()

    def tearDown(self) -> None:
        import config

        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_case_practice_page_and_evaluate_api_workflow(self) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = "default_student"
            sess["last_activity"] = time.time()

        page = self.client.get("/case-practice")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn(b"0.85 * ((600,000 + 150,000", page.data)

        cases_api = self.client.get("/api/case-practice/cases?difficulty=Beginner")
        self.assertEqual(cases_api.status_code, 200)
        payload = cases_api.get_json()
        self.assertTrue(payload["success"])
        self.assertTrue(all("sample_framework" not in c for c in payload["cases"]))

        eval_api = self.client.post(
            "/api/case-practice/evaluate",
            json={
                "case_id": "case_01",
                "clarifying_questions": "Exclude home-brewed coffee.",
                "framework_structure": "Segment city population and apply daily cafe purchase rate.",
                "assumptions_and_math": "Assume 1M buyers * 1.0 cup/day = 1M cups total.",
            },
        )
        self.assertEqual(eval_api.status_code, 200)
        eval_json = eval_api.get_json()
        self.assertIn("sample_framework", eval_json)
        self.assertIn("structure", eval_json["feedback"])
        self.assertIn("assumptions", eval_json["feedback"])
        self.assertIn("arithmetic", eval_json["feedback"])


if __name__ == "__main__":
    unittest.main()
