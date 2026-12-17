"""Tests for utils.ats_score_explainer."""

import unittest

from utils.ats_score_explainer import explain_ats_score


class TestATSScoreExplainer(unittest.TestCase):
    """Unit tests for explaining every ATS score."""

    def test_explain_ats_score_returns_band_and_factors(self):
        exp = explain_ats_score(84, ["Python", "SQL"], ["Docker"], has_quantified_impact=True)
        self.assertEqual(exp["band"], "Strong Match")
        self.assertEqual(len(exp["factors"]), 3)
        self.assertIn("Matched 2", exp["factors"][0])


if __name__ == "__main__":
    unittest.main()
