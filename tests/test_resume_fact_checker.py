"""
Tests for Resume Fact-Checking Checklist Subsystem (Issue #796)
===============================================================
Validates timeline date checking (inverted dates, future claims), extreme metrics
and GPA scale verification, profile link detection, credibility scoring, and API.
"""

import unittest
from app import create_app
from utils.resume_fact_checker import (
    check_date_timeline_consistency,
    check_metrics_and_numbers,
    check_contact_and_profiles,
    run_resume_fact_check,
)


class TestResumeFactChecker(unittest.TestCase):
    """Test suite for resume fact-checking checklist."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_check_date_timeline_consistency(self):
        """Identifies inverted date ranges and future claims."""
        bad_resume = "Software Engineer at TechCorp (2024 - 2021). Also Lead at NextGen (2035 - Present)."
        issues = check_date_timeline_consistency(bad_resume)
        self.assertGreaterEqual(len(issues), 2)
        types = [i["type"] for i in issues]
        self.assertIn("inverted_date_range", types)
        self.assertIn("future_date", types)

    def test_check_metrics_and_numbers(self):
        """Detects invalid GPA scales and extreme metric assertions."""
        text = "Achieved 850% boost in conversion. Academic score: GPA: 9.8 / 4.0."
        issues = check_metrics_and_numbers(text)
        self.assertEqual(len(issues), 2)
        types = [i["type"] for i in issues]
        self.assertIn("extreme_metric_claim", types)
        self.assertIn("invalid_gpa_scale", types)

    def test_check_contact_and_profiles(self):
        """Checks for GitHub, LinkedIn, and email address."""
        text = "Contact: john@example.com | https://github.com/johndoe | https://linkedin.com/in/johndoe"
        checks = check_contact_and_profiles(text)
        self.assertEqual(len(checks), 3)
        self.assertTrue(all(c["verified"] for c in checks))

    def test_run_resume_fact_check_clean(self):
        """Clean resume achieves high credibility score."""
        clean_resume = """
        John Doe
        Email: john.doe@example.com
        GitHub: https://github.com/johndoe
        LinkedIn: https://linkedin.com/in/johndoe
        Education: B.Tech Computer Science (2020 - 2024), CGPA: 8.5/10.0
        Experience: Junior Developer (2023 - Present)
        Improved system latency by 25%.
        """
        report = run_resume_fact_check(clean_resume)
        self.assertGreaterEqual(report["credibility_score"], 85)
        self.assertEqual(report["status"], "Verified")
        self.assertEqual(len(report["checklist"]), 3)

    def test_api_resume_fact_check(self):
        """POST /api/analysis/fact-check returns checklist JSON."""
        payload = {"resume_text": "Sample candidate text with email student@campus.edu"}
        response = self.client.post("/api/analysis/fact-check", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("credibility_score", data)
        self.assertIn("checklist", data)
        self.assertIn("status", data)


if __name__ == "__main__":
    unittest.main()
