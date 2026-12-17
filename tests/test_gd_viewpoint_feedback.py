"""Tests for utils.gd_viewpoint_feedback."""

import unittest

from utils.gd_viewpoint_feedback import (
    GDEvaluationResult,
    evaluate_gd_response_neutrally,
    sanitize_opinion_bias_in_feedback,
)


class TestGDViewpointFeedback(unittest.TestCase):
    """Unit tests for viewpoint-neutral group-discussion feedback."""

    def test_reasonable_opposing_viewpoints_both_score_well_when_supported(self):
        pro_remote = "Remote work improves focus because engineers avoid long commutes, for example saving two hours daily."
        pro_office = "In-office collaboration speeds up mentoring because junior developers can pair directly with seniors."

        res_a = evaluate_gd_response_neutrally(pro_remote)
        res_b = evaluate_gd_response_neutrally(pro_office)
        self.assertIsInstance(res_a, GDEvaluationResult)
        self.assertEqual(res_a.reasoning_score, 8)
        self.assertEqual(res_b.reasoning_score, 8)
        self.assertEqual(res_a.factual_errors, [])

    def test_sanitize_opinion_bias_replaces_dismissive_phrasing(self):
        biased = "Your opinion is wrong because remote work is always better."
        neutral = sanitize_opinion_bias_in_feedback(biased)
        self.assertNotIn("wrong", neutral.lower())
        self.assertIn("reasoning", neutral.lower())


if __name__ == "__main__":
    unittest.main()
