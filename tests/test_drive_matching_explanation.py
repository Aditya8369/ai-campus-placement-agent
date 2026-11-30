"""
Tests for Placement Drive Matching Explanation Subsystem (Issue #802)
=====================================================================
Validates CGPA cutoffs, branch eligibility, backlog policy enforcement,
skill match percentage, overall status assignment, and API response format.
"""

import unittest
from app import create_app
from utils.drive_matching_explanation import explain_drive_match


class TestDriveMatchingExplanation(unittest.TestCase):
    """Test suite for drive matching and eligibility explanation."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_explain_drive_match_fully_eligible(self):
        """Candidate satisfying all requirements receives status=Eligible."""
        profile = {
            "cgpa": 8.7,
            "branch": "Computer Science",
            "active_backlogs": 0,
            "skills": ["Python", "Django", "SQL", "Git"],
        }
        criteria = {
            "company_name": "Tech Corp",
            "role_title": "SDE-1",
            "min_cgpa": 7.5,
            "eligible_branches": ["Computer Science", "Information Technology"],
            "max_active_backlogs": 0,
            "required_skills": ["Python", "SQL"],
        }
        result = explain_drive_match(profile, criteria)
        self.assertEqual(result["status"], "Eligible")
        self.assertTrue(result["is_eligible"])
        self.assertEqual(len(result["skills_summary"]["matched_skills"]), 2)
        self.assertEqual(result["skills_summary"]["match_percentage"], 100.0)

    def test_explain_drive_match_cgpa_ineligible(self):
        """Candidate below CGPA cutoff receives status=Ineligible with clear message."""
        profile = {
            "cgpa": 6.8,
            "branch": "Computer Science",
            "active_backlogs": 0,
            "skills": ["Python", "SQL"],
        }
        criteria = {
            "min_cgpa": 7.5,
            "eligible_branches": ["Computer Science"],
            "max_active_backlogs": 0,
            "required_skills": ["Python"],
        }
        result = explain_drive_match(profile, criteria)
        self.assertEqual(result["status"], "Ineligible")
        self.assertFalse(result["is_eligible"])
        cgpa_item = next(r for r in result["criteria_breakdown"] if r["criteria"] == "CGPA Cutoff")
        self.assertFalse(cgpa_item["passed"])
        self.assertIn("falls below", cgpa_item["explanation"])

    def test_explain_drive_match_branch_ineligible(self):
        """Candidate with mismatched branch is flagged as ineligible."""
        profile = {
            "cgpa": 8.5,
            "branch": "Civil Engineering",
            "active_backlogs": 0,
            "skills": ["Python"],
        }
        criteria = {
            "min_cgpa": 7.0,
            "eligible_branches": ["Computer Science", "Electrical Engineering"],
            "max_active_backlogs": 0,
        }
        result = explain_drive_match(profile, criteria)
        self.assertEqual(result["status"], "Ineligible")
        branch_item = next(r for r in result["criteria_breakdown"] if r["criteria"] == "Branch / Discipline")
        self.assertFalse(branch_item["passed"])

    def test_explain_drive_match_partially_eligible_skills_gap(self):
        """Candidate meeting administrative criteria but missing >50% skills is Partially Eligible."""
        profile = {
            "cgpa": 8.2,
            "branch": "Computer Science",
            "active_backlogs": 0,
            "skills": ["HTML"],
        }
        criteria = {
            "min_cgpa": 7.0,
            "eligible_branches": ["Computer Science"],
            "max_active_backlogs": 0,
            "required_skills": ["Go", "Kubernetes", "gRPC", "Docker"],
        }
        result = explain_drive_match(profile, criteria)
        self.assertEqual(result["status"], "Partially Eligible")
        self.assertTrue(result["is_eligible"])
        self.assertIn("administrative eligibility", result["summary_verdict"])


    def test_api_explain_placement_drive_match_endpoint(self):
        """POST /api/placement-drives/explain-match returns JSON match breakdown."""
        payload = {
            "candidate_profile": {"cgpa": 8.0, "branch": "IT", "skills": ["Java"]},
            "drive_criteria": {"company_name": "Acme", "min_cgpa": 7.0, "eligible_branches": ["IT"]},
        }
        response = self.client.post("/api/placement-drives/explain-match", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("status", data)
        self.assertIn("criteria_breakdown", data)
        self.assertIn("skills_summary", data)


if __name__ == "__main__":
    unittest.main()
