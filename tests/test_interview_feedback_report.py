"""Tests for utils.interview_feedback_report."""

import unittest

from utils.interview_feedback_report import build_interview_feedback_report


class TestInterviewFeedbackReport(unittest.TestCase):
    """Unit tests for interview feedback reports."""

    def test_report_computes_average_score_and_preserves_questions(self):
        rep = build_interview_feedback_report(
            "iv-5",
            "Backend Engineer",
            [{"question": "Q1", "score": 8}, {"question": "Q2", "score": 9}],
        )
        self.assertEqual(rep["total_questions"], 2)
        self.assertEqual(rep["average_score"], 8.5)


if __name__ == "__main__":
    unittest.main()
