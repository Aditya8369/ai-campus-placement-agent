"""Tests for utils.interview_difficulty_selector."""

import unittest

from utils.interview_difficulty_selector import select_interview_difficulty


class TestInterviewDifficultySelector(unittest.TestCase):
    """Unit tests for interview difficulty selector."""

    def test_valid_difficulty_levels_and_invalid_rejection(self):
        res = select_interview_difficulty("Advanced")
        self.assertEqual(res["level"], "advanced")
        self.assertIn("System design", res["description"])
        with self.assertRaises(ValueError):
            select_interview_difficulty("impossible")


if __name__ == "__main__":
    unittest.main()
