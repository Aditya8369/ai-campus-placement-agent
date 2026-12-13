"""
Unit and integration tests for Question-Level Time and Accuracy Analysis (#1218).
"""

from __future__ import annotations

import os
import sys
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running pure-Python tests cleanly in environments without optional packages.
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

from utils.aptitude_engine import grade_aptitude_quiz, load_aptitude_question_bank
from utils.aptitude_service import evaluate_aptitude_submission, load_aptitude_questions
from utils.question_timing_service import analyze_question_timing, coerce_question_seconds


class TestQuestionTimingAnalyzer(unittest.TestCase):
    """Unit tests for question-level timing breakdown, topic ranking, and section pacing targets."""

    def test_timeline_topic_ranking_slow_wrong_and_section_targets(self) -> None:
        records = [
            {
                "question_number": 1,
                "question_id": "q1",
                "section": "quantitative",
                "section_label": "Quantitative Aptitude",
                "topic": "Percentages",
                "prompt": "Q1 prompt",
                "is_correct": True,
                "attempted": True,
                "time_spent_seconds": 30,
            },
            {
                "question_number": 2,
                "question_id": "q2",
                "section": "quantitative",
                "section_label": "Quantitative Aptitude",
                "topic": "Percentages",
                "prompt": "Q2 prompt",
                "is_correct": True,
                "attempted": True,
                "time_spent_seconds": 50,
            },
            {
                "question_number": 3,
                "question_id": "q3",
                "section": "data_interpretation",
                "section_label": "Data Interpretation",
                "topic": "Charts & Tables",
                "prompt": "Q3 prompt",
                "is_correct": False,
                "attempted": True,
                "time_spent_seconds": 125,
            },
            {
                "question_number": 4,
                "question_id": "q4",
                "section": "data_interpretation",
                "section_label": "Data Interpretation",
                "topic": "Charts & Tables",
                "prompt": "Q4 prompt",
                "is_correct": True,
                "attempted": True,
                "time_spent_seconds": 55,
            },
            {
                "question_number": 5,
                "question_id": "q5",
                "section": "logical_reasoning",
                "section_label": "Logical Reasoning",
                "topic": "Seating Arrangement",
                "prompt": "Q5 prompt",
                "is_correct": False,
                "attempted": True,
                "time_spent_seconds": 8,
            },
        ]

        analysis = analyze_question_timing(records, target_seconds_per_question=60.0)
        self.assertTrue(analysis["has_timing_data"])
        self.assertEqual(analysis["timed_question_count"], 5)
        self.assertEqual(analysis["total_tracked_seconds"], 268.0)

        # Chronological per-question timeline
        self.assertEqual([item["question_number"] for item in analysis["timeline"]], [1, 2, 3, 4, 5])
        self.assertEqual(analysis["timeline"][2]["status_tag"], "slow_wrong")
        self.assertEqual(analysis["timeline"][4]["status_tag"], "rushed_wrong")

        # Slow and wrong & rushed and wrong isolation
        self.assertEqual([q["question_id"] for q in analysis["slow_wrong_questions"]], ["q3"])
        self.assertEqual([q["question_id"] for q in analysis["rushed_wrong_questions"]], ["q5"])

        # Topics ranked by time per correct answer:
        # 1) Seating Arrangement (0 correct, 8s spent -> highest inefficiency priority)
        # 2) Charts & Tables (180s / 1 correct = 180.0s/correct)
        # 3) Percentages (80s / 2 correct = 40.0s/correct)
        topic_names = [t["topic"] for t in analysis["topics_by_time_per_correct"]]
        self.assertEqual(topic_names, ["Seating Arrangement", "Charts & Tables", "Percentages"])
        self.assertEqual(analysis["topics_by_time_per_correct"][1]["time_per_correct_seconds"], 180.0)
        self.assertEqual(analysis["topics_by_time_per_correct"][2]["time_per_correct_seconds"], 40.0)

        # Concrete per-section pacing target for every active section
        targets_by_sec = {s["section"]: s for s in analysis["section_pacing_targets"]}
        self.assertEqual(set(targets_by_sec.keys()), {"quantitative", "data_interpretation", "logical_reasoning"})
        self.assertEqual(targets_by_sec["data_interpretation"]["pattern"], "over_time")
        self.assertEqual(targets_by_sec["logical_reasoning"]["pattern"], "rushed")
        self.assertEqual(targets_by_sec["quantitative"]["pattern"], "balanced")

    def test_missing_or_zero_timing_data_returns_graceful_message(self) -> None:
        untimed = analyze_question_timing(
            [
                {"question_id": "q1", "topic": "Algebra", "is_correct": True, "attempted": True},
                {"question_id": "q2", "topic": "Algebra", "is_correct": False, "attempted": True, "time_spent_seconds": None},
            ]
        )
        self.assertFalse(untimed["has_timing_data"])
        self.assertEqual(untimed["timeline"], [])
        self.assertIn("not recorded", untimed["empty_message"])

        self.assertIsNone(coerce_question_seconds(None))
        self.assertEqual(coerce_question_seconds(-5), 0.0)
        self.assertEqual(coerce_question_seconds(9999), 3600.0)


class TestAptitudeGradingTimingIntegration(unittest.TestCase):
    """Verifies per-question timings flow through both aptitude engines and templates."""

    def test_aptitude_engine_records_timings_and_handles_untimed(self) -> None:
        bank = load_aptitude_question_bank()
        questions = bank["questions"][:3]
        timed_submissions = [
            {"question_id": questions[0]["id"], "selected_index": questions[0]["correct_index"], "time_spent_seconds": 25},
            {"question_id": questions[1]["id"], "selected_index": (questions[1]["correct_index"] + 1) % 4, "time_spent_seconds": 110},
            {"question_id": questions[2]["id"], "selected_index": questions[2]["correct_index"], "time_spent_seconds": 40},
        ]
        report = grade_aptitude_quiz(timed_submissions, total_seconds_spent=175)
        self.assertEqual(report["results"][1]["time_spent_seconds"], 110.0)
        self.assertTrue(report["timing_analysis"]["has_timing_data"])
        self.assertEqual(len(report["timing_analysis"]["slow_wrong_questions"]), 1)

        untimed_submissions = [
            {"question_id": q["id"], "selected_index": q["correct_index"]} for q in questions
        ]
        untimed_report = grade_aptitude_quiz(untimed_submissions, total_seconds_spent=0)
        self.assertFalse(untimed_report["timing_analysis"]["has_timing_data"])
        self.assertTrue(untimed_report["timing_analysis"]["empty_message"])

    def test_aptitude_service_evaluates_question_timings_dict(self) -> None:
        questions = load_aptitude_questions()[:2]
        q1, q2 = questions[0], questions[1]
        wrong_opt = next(opt for opt in q2["options"] if opt != q2["answer"])

        res = evaluate_aptitude_submission(
            question_ids=[q1["id"], q2["id"]],
            answers={q1["id"]: q1["answer"], q2["id"]: wrong_opt},
            time_taken_seconds=135,
            time_limit_seconds=120,
            question_timings={q1["id"]: 35, q2["id"]: 100},
        )
        self.assertEqual(res["reviews"][0]["time_spent_seconds"], 35.0)
        self.assertEqual(res["reviews"][1]["time_spent_seconds"], 100.0)
        self.assertTrue(res["timing_analysis"]["has_timing_data"])
        self.assertEqual(res["timing_analysis"]["slow_wrong_questions"][0]["question_id"], q2["id"])

    def test_result_templates_include_timing_sections(self) -> None:
        apt_html = (PROJECT_ROOT / "templates" / "aptitude.html").read_text(encoding="utf-8")
        trainer_html = (PROJECT_ROOT / "templates" / "aptitude_trainer.html").read_text(encoding="utf-8")
        self.assertIn("questionTimingAnalysisSection", apt_html)
        self.assertIn("noTimingDataNotice", apt_html)
        self.assertIn("aptTimingAnalysisPanel", trainer_html)
        self.assertIn("aptNoTimingMessage", trainer_html)


@unittest.skipUnless(HAS_FLASK, "Flask required for route integration test")
class TestAptitudeTrainerGradeRouteTiming(unittest.TestCase):
    """Tests /api/aptitude/grade returns question-level timing analysis."""

    def test_grade_endpoint_returns_timing_analysis(self) -> None:
        from blueprints.aptitude_trainer import aptitude_trainer_bp

        bank = load_aptitude_question_bank()
        q1, q2 = bank["questions"][0], bank["questions"][1]

        app = flask.Flask(__name__)
        app.secret_key = "test-secret"
        app.register_blueprint(aptitude_trainer_bp)
        client = app.test_client()

        resp = client.post(
            "/api/aptitude/grade",
            json={
                "total_seconds_spent": 140,
                "answers": [
                    {"question_id": q1["id"], "selected_index": q1["correct_index"], "time_spent_seconds": 30},
                    {"question_id": q2["id"], "selected_index": (q2["correct_index"] + 1) % 4, "time_spent_seconds": 110},
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["timing_analysis"]["has_timing_data"])
        self.assertEqual(len(data["timing_analysis"]["timeline"]), 2)


if __name__ == "__main__":
    unittest.main()
