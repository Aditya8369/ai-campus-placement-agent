"""Tests for utils.ai_score_range_validator."""

import unittest

from utils.ai_score_range_validator import ScoreValidationResult, validate_ai_scores


class TestAIScoreRangeValidator(unittest.TestCase):
    """Unit tests for validating AI scores against documented ranges."""

    def test_valid_scores_pass_validation(self):
        result = validate_ai_scores(
            {
                "ats_score": 85,
                "readiness_score": 78.5,
                "skill_match_score": 90,
                "communication_score": 8.0,
                "confidence_rating": 4,
            }
        )
        self.assertIsInstance(result, ScoreValidationResult)
        self.assertTrue(result.is_valid)
        self.assertEqual(result.out_of_range_fields, [])
        self.assertEqual(result.missing_fields, [])
        self.assertEqual(result.normalized_scores["ats_score"], 85.0)

    def test_negative_or_over_max_scores_are_rejected_by_default(self):
        result = validate_ai_scores({"ats_score": -10, "communication_score": 15})
        self.assertFalse(result.is_valid)
        self.assertIn("ats_score", result.out_of_range_fields)
        self.assertIn("communication_score", result.out_of_range_fields)
        self.assertIsNone(result.normalized_scores["ats_score"])
        self.assertIn("retry", result.error_message.lower())

    def test_clamp_mode_normalizes_out_of_range_values(self):
        result = validate_ai_scores({"ats_score": 120, "confidence_rating": 0}, clamp_out_of_range=True)
        self.assertTrue(result.is_valid)
        self.assertEqual(result.normalized_scores["ats_score"], 100.0)
        self.assertEqual(result.normalized_scores["confidence_rating"], 1.0)

    def test_boolean_and_nan_scores_are_flagged(self):
        result = validate_ai_scores({"ats_score": True, "readiness_score": float("nan")})
        self.assertFalse(result.is_valid)
        self.assertEqual(result.out_of_range_fields, ["ats_score", "readiness_score"])


if __name__ == "__main__":
    unittest.main()
