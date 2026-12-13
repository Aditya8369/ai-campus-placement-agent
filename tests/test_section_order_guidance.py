"""Tests for fresher & experienced resume section ordering guidance (#1133)."""

import importlib.util
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

HAS_FLASK = importlib.util.find_spec("flask") is not None

from utils.section_order_service import (  # noqa: E402
    analyze_resume_section_order,
    detect_resume_section_order,
)


FRESHER_WEAK_RESUME = """
Summary
Motivated Computer Science student seeking a software engineering internship.

Work Experience
Software Intern, Beta Labs (May 2025 - Jul 2025)
- Assisted with unit test fixes in Python.

Education
B.Tech Computer Science, NIT Campus (2022 - 2026) - CGPA 8.6

Projects
Campus Placement Tracker
- Built REST APIs with Flask and SQLite.

Technical Skills
Python, SQL, JavaScript, Git

Achievements
Winner, Campus Hackathon 2025
"""

FRESHER_GOOD_RESUME = """
Professional Summary
Final-year Computer Science undergraduate with strong full-stack projects.

Education
B.Tech in Computer Science & Engineering, 2026, CGPA 8.9/10

Projects
Distributed Task Queue
- Built a worker queue in Python with retries and metrics.

Skills
Python, Flask, PostgreSQL, Docker, React

Achievements
First Place at Smart India Hackathon Regional Round
"""

EXPERIENCED_WEAK_RESUME = """
Education
B.E. in Information Technology, State University, 2019

Projects
Internal Developer Portal
- Migrated legacy dashboards to React.

Skills
Python, Go, Kubernetes, AWS, Terraform

Work Experience
Software Engineer, CloudScale Inc. (2020 - 2025)
- Designed high-throughput event pipelines handling 50k events/sec.
- Led API latency reduction initiatives across 4 microservices.
"""

EXPERIENCED_GOOD_RESUME = """
Summary
Backend Engineer with 4 years of experience scaling distributed Python services.

Experience
Software Engineer, CloudScale Inc. (2021 - Present)
- Architected multi-region billing workers in Python and PostgreSQL.

Projects
Open-Source Rate Limiter
- Published token-bucket Redis middleware with 1k+ weekly downloads.

Skills
Python, PostgreSQL, Redis, Kubernetes

Education
B.Tech Computer Science, 2021
"""


class TestResumeSectionOrderGuidance(unittest.TestCase):
    """Covers fresher & experienced order checks, undetectable layouts, and profile inference."""

    def test_fresher_with_experience_before_projects_shows_suggestion(self):
        result = analyze_resume_section_order(FRESHER_WEAK_RESUME)
        self.assertTrue(result["detected"])
        self.assertTrue(result["reliable"])
        self.assertTrue(result["should_show"])
        self.assertEqual(result["profile_type"], "fresher")
        self.assertLess(
            result["detected_order"].index("experience"),
            result["detected_order"].index("projects"),
        )
        self.assertEqual(
            result["recommended_order"],
            ["summary", "education", "projects", "skills", "achievements", "experience"],
        )
        self.assertIn("Education, Projects, and Skills", result["reason"])

    def test_fresher_already_in_good_order_shows_no_suggestion(self):
        result = analyze_resume_section_order(FRESHER_GOOD_RESUME)
        self.assertTrue(result["detected"])
        self.assertTrue(result["reliable"])
        self.assertEqual(result["profile_type"], "fresher")
        self.assertFalse(result["should_show"])
        self.assertEqual(result["reason"], "")

    def test_experienced_with_education_before_experience_shows_suggestion(self):
        result = analyze_resume_section_order(EXPERIENCED_WEAK_RESUME)
        self.assertTrue(result["detected"])
        self.assertTrue(result["reliable"])
        self.assertEqual(result["profile_type"], "experienced")
        self.assertTrue(result["should_show"])
        self.assertEqual(result["recommended_order"][0], "experience")
        self.assertIn("Work Experience near the top", result["reason"])

    def test_experienced_already_in_good_order_shows_no_suggestion(self):
        result = analyze_resume_section_order(EXPERIENCED_GOOD_RESUME)
        self.assertTrue(result["detected"])
        self.assertTrue(result["reliable"])
        self.assertEqual(result["profile_type"], "experienced")
        self.assertFalse(result["should_show"])
        self.assertEqual(result["reason"], "")

    def test_undetectable_or_corrupt_layouts_produce_no_output(self):
        samples = [
            "",
            "Plain prose paragraph discussing coding skills, university courses, and project ideas without any headings at all.",
            "Education\nB.Tech Computer Science, 2026, GPA 8.5, coursework in algorithms and databases.",
            "Education\nExperience\nProjects\nSkills",  # bare headings without body content
            "Education\nB.Tech 2026\nProjects\nBuilt app\n" + ("\ufffd" * 6),  # corrupt PDF extraction
        ]
        for sample in samples:
            result = analyze_resume_section_order(sample)
            self.assertFalse(result["detected"], f"Expected undetected for sample: {sample!r}")
            self.assertFalse(result["reliable"])
            self.assertFalse(result["should_show"])
            self.assertEqual(result["reason"], "")

    def test_decorated_markdown_headings_and_explicit_profile_override(self):
        markdown_resume = """
        ## 1. Education:
        B.Tech IT 2026, CGPA 8.4 with coursework in operating systems and DBMS.

        ## 2. Projects:
        Placement analytics dashboard in Flask and SQLite.

        ## 3. Technical Skills:
        Python, Flask, SQL, HTML, CSS
        """
        detected = detect_resume_section_order(markdown_resume)
        self.assertTrue(detected["reliable"])
        self.assertEqual(detected["detected_order"], ["education", "projects", "skills"])

        fresher_res = analyze_resume_section_order(markdown_resume, profile_type="fresher")
        self.assertFalse(fresher_res["should_show"])

        exp_override = analyze_resume_section_order(
            EXPERIENCED_GOOD_RESUME,
            profile_type="fresher",
        )
        self.assertEqual(exp_override["profile_type"], "fresher")
        self.assertTrue(exp_override["should_show"])


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestResumeSectionOrderEndpoint(unittest.TestCase):
    """Integration test for /api/resume/section-order endpoint."""

    def test_section_order_endpoint_returns_expected_payload(self):
        from app import app

        app.config["TESTING"] = True
        with app.test_client() as client:
            bad = client.post("/api/resume/section-order", json={"resume_text": ""})
            self.assertEqual(bad.status_code, 400)

            weak = client.post("/api/resume/section-order", json={"resume_text": FRESHER_WEAK_RESUME})
            self.assertEqual(weak.status_code, 200)
            weak_data = weak.get_json()["section_order"]
            self.assertTrue(weak_data["should_show"])
            self.assertEqual(weak_data["profile_type"], "fresher")

            good = client.post("/api/resume/section-order", json={"resume_text": FRESHER_GOOD_RESUME})
            self.assertEqual(good.status_code, 200)
            self.assertFalse(good.get_json()["section_order"]["should_show"])


if __name__ == "__main__":
    unittest.main()
