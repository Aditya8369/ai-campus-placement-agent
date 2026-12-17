"""Tests for Issue #1940: curated Data Science / ML / Analytics mock interview track."""

import json
import unittest
from pathlib import Path

from utils.data_ml_interview_service import (
    DATA_ML_QUESTIONS_PATH,
    TOPIC_ORDER,
    TRACK_DATA_ML,
    TRACK_GENERAL,
    VALID_DIFFICULTIES,
    build_data_ml_session_questions,
    filter_data_ml_questions,
    get_data_ml_track_summary,
    load_data_ml_questions,
    normalize_interview_track,
)
from utils.interview_difficulty_service import (
    DIFFICULTY_INTERMEDIATE,
    generate_difficulty_interview_questions,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestDataMLInterviewTrack(unittest.TestCase):
    def test_curated_file_has_at_least_40_tagged_questions_across_all_topics(self):
        payload = load_data_ml_questions(DATA_ML_QUESTIONS_PATH)
        questions = payload["questions"]
        self.assertGreaterEqual(len(questions), 40)

        topics_seen = set()
        for q in questions:
            self.assertIn(q["topic"], TOPIC_ORDER)
            self.assertIn(q["difficulty"], VALID_DIFFICULTIES)
            self.assertTrue(q["topic_label"])
            self.assertTrue(q["question"])
            topics_seen.add(q["topic"])

        self.assertEqual(topics_seen, set(TOPIC_ORDER))

        summary = get_data_ml_track_summary()
        self.assertGreaterEqual(summary["total_questions"], 40)
        for topic_info in summary["topics"]:
            self.assertGreaterEqual(topic_info["count"], 5)

    def test_track_normalization_defaults_to_general_preserving_existing_flows(self):
        self.assertEqual(normalize_interview_track(None), TRACK_GENERAL)
        self.assertEqual(normalize_interview_track(""), TRACK_GENERAL)
        self.assertEqual(normalize_interview_track("software"), TRACK_GENERAL)
        self.assertEqual(normalize_interview_track("data_ml"), TRACK_DATA_ML)
        self.assertEqual(normalize_interview_track("ml"), TRACK_DATA_ML)
        self.assertEqual(normalize_interview_track("analytics"), TRACK_DATA_ML)

    def test_session_builder_balances_topics_and_respects_filters(self):
        balanced = build_data_ml_session_questions(difficulty="Intermediate", count=10)
        self.assertEqual(len(balanced), 10)
        topics_in_session = {q["topic"] for q in balanced}
        self.assertEqual(topics_in_session, set(TOPIC_ORDER))
        for idx, q in enumerate(balanced):
            self.assertEqual(q["index"], idx)
            self.assertEqual(q["track"], TRACK_DATA_ML)
            self.assertIn(q["difficulty"], VALID_DIFFICULTIES)

        prob_only = build_data_ml_session_questions(difficulty="Beginner", topic="probability", count=5)
        self.assertEqual(len(prob_only), 5)
        self.assertTrue(all(q["topic"] == "probability" for q in prob_only))
        self.assertEqual(prob_only[0]["difficulty"], "Beginner")

        adv_stats = filter_data_ml_questions(topic="statistics", difficulty="Advanced")
        self.assertGreaterEqual(len(adv_stats), 2)
        self.assertTrue(all(q["topic"] == "statistics" and q["difficulty"] == "Advanced" for q in adv_stats))

    def test_existing_software_difficulty_track_is_unaffected(self):
        existing = generate_difficulty_interview_questions(
            difficulty=DIFFICULTY_INTERMEDIATE,
            target_company="General",
            target_role="Software Engineer",
        )
        self.assertTrue(existing)
        self.assertTrue(all(q.get("type") in ("HR", "Technical", "Behavioral") for q in existing))

    def test_routes_and_templates_expose_track_selector(self):
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        interview_tpl = (REPO_ROOT / "templates" / "interview.html").read_text(encoding="utf-8")
        dash_tpl = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")

        self.assertIn("build_data_ml_session_questions", interview_py)
        self.assertIn('"/api/interview/data-ml-questions"', interview_py)
        self.assertIn('id="interviewTrackSelector"', interview_tpl)
        self.assertIn('id="btnSelectDataMlTrack"', interview_tpl)
        self.assertIn('id="dataMlTopicFilter"', interview_tpl)
        self.assertIn("?track=data_ml", dash_tpl)


if __name__ == "__main__":
    unittest.main()
