"""
Tests for Analysis Cost & Token Estimation Before Submission (Issue #794)
========================================================================
Validates text-to-token heuristics, prompt overhead calculation, candidate token
projections, monetary conversion in USD and INR, complexity tier assignment,
and the pre-submission API endpoint.
"""

import unittest
from app import create_app
from utils.analysis_cost_estimator import (
    estimate_tokens_from_text,
    calculate_analysis_cost_estimation,
    BASE_PROMPT_OVERHEAD_TOKENS,
    TYPICAL_OUTPUT_TOKENS,
)


class TestAnalysisCostEstimation(unittest.TestCase):
    """Test suite for analysis cost estimation before submission."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_estimate_tokens_from_text(self):
        """Calculates approximate token counts accurately for text."""
        self.assertEqual(estimate_tokens_from_text(""), 0)
        
        sample = "Python software engineer with 2 years of experience building web applications."
        tokens = estimate_tokens_from_text(sample)
        self.assertGreater(tokens, 5)
        self.assertLess(tokens, 50)

    def test_calculate_analysis_cost_estimation_empty(self):
        """Computes baseline system prompt overhead when inputs are empty."""
        result = calculate_analysis_cost_estimation("", "")
        self.assertTrue(result["success"])
        self.assertGreaterEqual(
            result["tokens"]["estimated_prompt_tokens"], BASE_PROMPT_OVERHEAD_TOKENS
        )
        self.assertGreater(result["tokens"]["estimated_output_tokens"], 0)
        self.assertGreater(result["cost"]["estimated_cost_usd"], 0.0)
        self.assertIn("₹", result["cost"]["formatted_inr"])
        self.assertIn("$", result["cost"]["formatted_usd"])

    def test_calculate_analysis_cost_estimation_full_inputs(self):
        """Calculates tokens and complexity tier for full resume and job description."""
        resume = "Experienced Data Scientist skilled in PyTorch, TensorFlow, NLP, and SQL. " * 30
        jd = "Seeking Machine Learning Engineer with experience in transformer architectures. " * 40

        result = calculate_analysis_cost_estimation(
            resume_text=resume,
            job_description=jd,
            target_company="Google",
            target_role="ML Engineer",
            include_interview_prep=True,
        )

        self.assertGreater(result["input_metrics"]["resume_tokens"], 100)
        self.assertGreater(result["input_metrics"]["jd_tokens"], 100)
        self.assertIn(result["complexity"], ["Medium", "High"])
        self.assertIn("Comprehensive Match Analysis", result["tier_label"])


    def test_api_estimate_analysis_cost_endpoint(self):
        """POST /api/analysis/estimate-cost returns JSON estimation summary."""
        payload = {
            "resume_text": "Sample resume text for junior frontend developer.",
            "job_description": "React, TypeScript, CSS, HTML5 developer role.",
            "target_company": "Microsoft",
            "target_role": "Frontend Developer",
            "include_interview_prep": True,
        }
        response = self.client.post("/api/analysis/estimate-cost", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("tokens", data)
        self.assertIn("cost", data)
        self.assertIn("complexity", data)
        self.assertIn("display_note", data)


if __name__ == "__main__":
    unittest.main()
