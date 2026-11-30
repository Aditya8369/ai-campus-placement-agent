"""
Tests for Portfolio Project Recommendations Service (#SkillGapPortfolio).
========================================================================
Validates that:
1. For each major missing skill, 2 to 3 project ideas are suggested.
2. Each project provides:
   - A one-line goal
   - Suggested tech stack combining the missing skill + candidate's existing skills
   - 3-5 item feature checklist
   - Calibrated difficulty level (Beginner, Intermediate, Advanced)
   - ATS resume bullet template with bracketed placeholders ([Action Verb], [metric], etc.)
3. Existing student skills are directly leveraged in the suggested tech stack.
4. API endpoints GET /api/analysis/<id>/portfolio-projects and POST /api/portfolio-projects/suggest work properly.
"""

import unittest
from unittest.mock import MagicMock, patch
from utils.portfolio_project_service import (
    suggest_portfolio_projects_for_skill,
    generate_portfolio_project_recommendations,
    enrich_skill_gaps_with_portfolio_projects,
    _select_complementary_skills,
    _synthesize_dynamic_project_ideas,
    CURATED_PORTFOLIO_PROJECTS_CATALOG,
)


class TestPortfolioProjectService(unittest.TestCase):
    """Unit tests for portfolio project recommendation logic."""

    def test_curated_skill_generates_2_to_3_projects(self):
        """Curated skills like Docker should return 2 to 3 tailored project ideas."""
        candidate_skills = ["Python", "Flask", "PostgreSQL", "Git"]
        projects = suggest_portfolio_projects_for_skill("Docker", candidate_skills=candidate_skills)

        self.assertGreaterEqual(len(projects), 2)
        self.assertLessEqual(len(projects), 3)

        for proj in projects:
            self.assertIn("title", proj)
            self.assertTrue(proj["title"])

            # 1. One-line goal
            self.assertIn("goal", proj)
            self.assertTrue(len(proj["goal"]) > 10)

            # 2. Suggested tech stack
            self.assertIn("tech_stack", proj)
            self.assertIsInstance(proj["tech_stack"], list)
            self.assertIn("Docker", proj["tech_stack"])

            # 3. Feature checklist (3-5 items)
            self.assertIn("feature_checklist", proj)
            self.assertIsInstance(proj["feature_checklist"], list)
            self.assertGreaterEqual(len(proj["feature_checklist"]), 3)
            self.assertLessEqual(len(proj["feature_checklist"]), 5)

            # 4. Difficulty
            self.assertIn("difficulty", proj)
            self.assertIn(proj["difficulty"], ["Beginner", "Intermediate", "Advanced"])

            # 5. ATS resume bullet template with bracketed placeholders
            self.assertIn("resume_bullet_template", proj)
            self.assertIn("[", proj["resume_bullet_template"])
            self.assertIn("]", proj["resume_bullet_template"])

    def test_projects_build_on_candidate_existing_skills(self):
        """Tech stack should integrate skills the candidate already has so projects feel achievable."""
        candidate_skills = ["Python", "PostgreSQL", "Git", "REST APIs"]
        projects = suggest_portfolio_projects_for_skill(
            skill_name="Redis",
            candidate_skills=candidate_skills,
            role_name="Backend Developer"
        )

        self.assertGreaterEqual(len(projects), 2)
        found_leveraged = False
        for proj in projects:
            leveraged = proj.get("existing_skills_leveraged", [])
            # Should identify candidate skills leveraged
            for s in leveraged:
                if any(cs.lower() == s.lower() for cs in candidate_skills):
                    found_leveraged = True
                    break
        self.assertTrue(found_leveraged, "Projects should leverage candidate's existing skills in tech stack.")

    def test_arbitrary_unseen_skill_generates_synthesized_projects(self):
        """Unseen skills (e.g. Terraform, GraphQL) should generate 2-3 dynamic structured ideas."""
        candidate_skills = ["Go", "Docker", "Linux"]
        projects = suggest_portfolio_projects_for_skill(
            skill_name="Terraform",
            candidate_skills=candidate_skills,
            role_name="Cloud Engineer"
        )

        self.assertEqual(len(projects), 3)
        for proj in projects:
            self.assertIn("Terraform", proj["tech_stack"])
            self.assertTrue(proj["goal"])
            self.assertGreaterEqual(len(proj["feature_checklist"]), 3)
            self.assertIn(proj["difficulty"], ["Beginner", "Intermediate", "Advanced"])
            self.assertIn("[", proj["resume_bullet_template"])
            self.assertIn("]", proj["resume_bullet_template"])

    def test_generate_portfolio_project_recommendations_report(self):
        """Generates comprehensive recommendations report across multiple missing skills."""
        missing_skills = ["Docker", "Kubernetes", "Redis"]
        candidate_skills = ["Python", "Django", "SQL"]

        report = generate_portfolio_project_recommendations(
            missing_skills=missing_skills,
            candidate_skills=candidate_skills,
            role_name="Software Developer",
            max_skills=3
        )

        self.assertIn("recommendations_by_skill", report)
        self.assertEqual(len(report["recommendations_by_skill"]), 3)
        self.assertGreaterEqual(report["total_projects_suggested"], 6)
        self.assertGreaterEqual(len(report["prioritized_portfolio_projects"]), 6)
        self.assertIsInstance(report["student_skills_leveraged"], list)

    def test_enrich_skill_gaps_with_portfolio_projects(self):
        """Enriches standard skill gap dicts with portfolio project idea structures."""
        skill_gaps = [
            {"skill": "Docker", "priority": "High", "importance": "High"},
            {"skill": "TypeScript", "priority": "Medium", "importance": "Medium"}
        ]
        candidate_skills = ["JavaScript", "HTML", "CSS", "React"]

        enriched = enrich_skill_gaps_with_portfolio_projects(
            skill_gaps,
            candidate_skills=candidate_skills,
            role_name="Frontend Developer"
        )

        self.assertEqual(len(enriched), 2)
        for item in enriched:
            self.assertTrue(item["has_portfolio_projects"])
            self.assertGreaterEqual(item["portfolio_projects_count"], 2)
            self.assertIsInstance(item["portfolio_project_ideas"], list)
            first_idea = item["portfolio_project_ideas"][0]
            self.assertTrue(first_idea["goal"])
            self.assertTrue(first_idea["tech_stack"])
            self.assertTrue(first_idea["resume_bullet_template"])

    def test_empty_or_whitespace_skill_returns_empty_list(self):
        """Edge case: empty or whitespace skill returns empty list."""
        self.assertEqual(suggest_portfolio_projects_for_skill(""), [])
        self.assertEqual(suggest_portfolio_projects_for_skill("   "), [])
        self.assertEqual(suggest_portfolio_projects_for_skill(None), [])


class TestPortfolioProjectApiEndpoints(unittest.TestCase):
    """Tests for the Flask API endpoints."""

    def setUp(self):
        from app import app
        self.app = app
        self.client = self.app.test_client()

    def test_api_suggest_portfolio_projects_single_skill(self):
        """POST /api/portfolio-projects/suggest with single skill."""
        payload = {
            "skill": "Docker",
            "candidate_skills": ["Python", "Flask", "SQLite"],
            "role_name": "Backend Developer"
        }
        res = self.client.post("/api/portfolio-projects/suggest", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertGreaterEqual(data.get("count", 0), 2)
        self.assertIsInstance(data.get("project_ideas"), list)
        idea = data["project_ideas"][0]
        self.assertIn("goal", idea)
        self.assertIn("tech_stack", idea)
        self.assertIn("feature_checklist", idea)
        self.assertIn("resume_bullet_template", idea)

    def test_api_suggest_portfolio_projects_multiple_skills(self):
        """POST /api/portfolio-projects/suggest with list of skills."""
        payload = {
            "skills": ["Docker", "Redis"],
            "candidate_skills": ["Node.js", "Express", "MongoDB"],
            "role_name": "Full Stack Developer"
        }
        res = self.client.post("/api/portfolio-projects/suggest", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("recommendations_by_skill", data)
        self.assertIn("Docker", data["recommendations_by_skill"])
        self.assertIn("Redis", data["recommendations_by_skill"])

    def test_api_suggest_portfolio_projects_missing_skill_parameter(self):
        """POST /api/portfolio-projects/suggest with missing skill parameter returns 400."""
        res = self.client.post("/api/portfolio-projects/suggest", json={})
        self.assertEqual(res.status_code, 400)
        data = res.get_json()
        self.assertFalse(data.get("success"))

    @patch("routes.analysis.get_analysis")
    @patch("routes.analysis._is_student_authorized", return_value=True)
    def test_api_get_analysis_portfolio_projects(self, mock_auth, mock_get_analysis):
        """GET /api/analysis/<id>/portfolio-projects returns tailored project recommendations."""
        mock_get_analysis.return_value = {
            "id": "test_analysis_123",
            "resume_text": "Experienced Python and SQL developer with Git knowledge.",
            "results": {
                "skills": ["Python", "SQL", "Git"],
                "skill_gap": [
                    {"skill": "Docker", "priority": "High"},
                    {"skill": "Redis", "priority": "Medium"}
                ]
            }
        }

        res = self.client.get("/api/analysis/test_analysis_123/portfolio-projects?role=backend_developer")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data.get("success"))
        self.assertIn("recommendations_by_skill", data)
        self.assertIn("prioritized_portfolio_projects", data)


if __name__ == "__main__":
    unittest.main()
