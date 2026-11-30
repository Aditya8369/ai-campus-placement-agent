"""
Tests for Role Transition Planner Subsystem (Issue #800)
=========================================================
Validates role key normalization, transferable skills detection, gap identification,
feasibility score calculation, 3-phase roadmap generation, and API endpoint.
"""

import unittest
from app import create_app
from utils.role_transition_planner import (
    normalize_role_key,
    plan_role_transition,
    ROLE_SKILL_DOMAINS,
)


class TestRoleTransitionPlanner(unittest.TestCase):
    """Test suite for role transition planner."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_normalize_role_key(self):
        """Normalizes free-text role strings to domain lookup keys."""
        self.assertEqual(normalize_role_key("Software Engineer"), "software_engineer")
        self.assertEqual(normalize_role_key("Data Analyst"), "data_analyst")
        self.assertEqual(normalize_role_key("Backend Developer"), "backend_developer")

    def test_plan_role_transition_data_to_ml(self):
        """Pivoting from Data Analyst to Machine Learning Engineer identifies transferable SQL and math."""
        plan = plan_role_transition(
            current_role="Data Analyst",
            target_role="Machine Learning Engineer",
            candidate_skills=["SQL", "Pandas", "Python", "Data Cleaning"],
            target_timeline_months=6,
        )

        self.assertTrue(plan["success"])
        self.assertGreaterEqual(plan["feasibility_score"], 50)
        self.assertIn("SQL", plan["transferable_skills"])
        self.assertGreater(len(plan["gap_skills"]), 0)
        self.assertEqual(len(plan["phases"]), 3)
        self.assertEqual(plan["phases"][0]["phase"], 1)

    def test_plan_role_transition_unrelated_roles(self):
        """Calculates lower feasibility but still provides roadmap for unrelated transitions."""
        plan = plan_role_transition(
            current_role="Mechanical Engineer",
            target_role="DevOps Engineer",
            candidate_skills=["AutoCAD", "MATLAB"],
            target_timeline_months=3,
        )
        self.assertTrue(plan["success"])
        self.assertLessEqual(plan["feasibility_score"], 65)
        self.assertGreater(len(plan["gap_skills"]), 0)

    def test_api_plan_role_transition_endpoint(self):
        """POST /api/career/role-transition-plan returns transition roadmap JSON."""
        payload = {
            "current_role": "QA Engineer",
            "target_role": "Software Engineer",
            "skills": ["Selenium", "Git", "Python"],
            "timeline_months": 6,
        }
        response = self.client.post("/api/career/role-transition-plan", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("feasibility_score", data)
        self.assertIn("phases", data)
        self.assertIn("transferable_skills", data)


if __name__ == "__main__":
    unittest.main()
