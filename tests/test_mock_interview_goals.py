"""Tests for utils.mock_interview_goals."""

import unittest

from utils.mock_interview_goals import evaluate_interview_goal_progress


class TestMockInterviewGoals(unittest.TestCase):
    """Unit tests for mock interview performance goals."""

    def test_goal_progress_computes_percentage_and_score_status(self):
        res = evaluate_interview_goal_progress(3, 5, average_score=8.4, target_score=8.0)
        self.assertEqual(res["sessions_progress_percent"], 60)
        self.assertTrue(res["score_goal_met"])


if __name__ == "__main__":
    unittest.main()
