"""Tests for utils.answer_improvement_examples."""

import unittest

from utils.answer_improvement_examples import build_answer_improvement_example


class TestAnswerImprovementExamples(unittest.TestCase):
    """Unit tests for answer improvement examples."""

    def test_example_contains_weak_strong_and_explanation(self):
        ex = build_answer_improvement_example("backend")
        self.assertIn("weak_example", ex)
        self.assertIn("strong_example", ex)
        self.assertIn("why_it_works", ex)


if __name__ == "__main__":
    unittest.main()
