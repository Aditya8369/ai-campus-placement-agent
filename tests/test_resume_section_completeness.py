"""
Tests for Resume Section Completeness Guide (Issue #799)
========================================================
Validates core section identification (Contact, Education, Skills, Projects, Experience),
missing section detection, completeness scoring, and API response format.
"""

import unittest
from app import create_app
from tests.resume_fixtures import load_resume_fixture
from utils.resume_section_completeness import (
    evaluate_section_completeness,
    REQUIRED_CORE_SECTIONS,
)


class TestResumeSectionCompleteness(unittest.TestCase):
    """Test suite for resume section completeness guide."""

    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_empty_resume_text(self):
        """Empty text yields 0 score and lists all core sections as missing."""
        result = evaluate_section_completeness("")
        self.assertEqual(result["completeness_score"], 0)
        self.assertEqual(result["status"], "Incomplete")
        self.assertEqual(len(result["missing_core_sections"]), len(REQUIRED_CORE_SECTIONS))

    def test_complete_resume_structure(self):
        """Full resume with all required core sections achieves >= 85 score."""
        resume = """
        Jane Doe | email: jane@example.com | github.com/janedoe | phone: 9876543210
        Summary: Aspiring Cloud Engineer with a background in distributed systems.
        Education:
        B.Tech in Information Technology, XYZ University, CGPA: 9.1
        Technical Skills:
        Python, Go, Kubernetes, Docker, AWS, PostgreSQL, Redis, Linux
        Projects:
        1. Cloud Placement Portal: Microservices based student portal.
        2. Resume Evaluator: ATS scoring engine built with Flask and Python.
        Work Experience:
        DevOps Intern at TechCorp: Configured CI/CD pipelines and automated testing.
        Certifications:
        AWS Solutions Architect Associate (2024).
        """
        result = evaluate_section_completeness(resume)
        self.assertGreaterEqual(result["completeness_score"], 90)
        self.assertEqual(len(result["missing_core_sections"]), 0)
        self.assertIn("Complete", result["status"])

    def test_partial_resume_detects_missing_sections(self):
        """Identifies specific missing sections when omitted from resume."""
        partial_resume = """
        John Smith | email: john@example.com
        Education:
        B.Tech Computer Science, 2024.
        Technical Skills:
        Java, Spring Boot, MySQL.
        """
        # Missing Experience and Projects
        result = evaluate_section_completeness(partial_resume)
        self.assertIn("Projects & Practical Work", result["missing_core_sections"])
        self.assertIn("Experience & Internships", result["missing_core_sections"])
        self.assertLess(result["completeness_score"], 80)
        self.assertGreater(len(result["recommendations"]), 0)

    def test_api_resume_section_completeness_endpoint(self):
        """POST /api/analysis/section-completeness returns JSON report."""
        payload = {"resume_text": "Email: user@example.com. Skills: Python. Education: B.Tech."}
        response = self.client.post("/api/analysis/section-completeness", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("completeness_score", data)
        self.assertIn("missing_core_sections", data)
        self.assertIn("section_breakdown", data)

    def test_synthetic_fixtures_completeness_profiles(self):
        """Evaluates completeness across rich and incomplete synthetic fixture files."""
        experienced = evaluate_section_completeness(load_resume_fixture("experienced_resume.txt"))
        self.assertGreaterEqual(experienced["completeness_score"], 85)

        many_proj = evaluate_section_completeness(load_resume_fixture("many_projects_resume.txt"))
        self.assertGreaterEqual(many_proj["completeness_score"], 80)

        missing = evaluate_section_completeness(load_resume_fixture("missing_sections_resume.txt"))
        self.assertLess(missing["completeness_score"], 50)
        self.assertIn("Experience & Internships", missing["missing_core_sections"])
        self.assertIn("Projects & Practical Work", missing["missing_core_sections"])

        short = evaluate_section_completeness(load_resume_fixture("short_resume.txt"))
        self.assertLess(short["completeness_score"], experienced["completeness_score"])


if __name__ == "__main__":
    unittest.main()
