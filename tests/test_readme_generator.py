from pathlib import Path
import unittest

from utils.readme_generator_service import (
    extract_resume_projects,
    generate_project_readme,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class ProjectReadmeGeneratorTests(unittest.TestCase):
    def test_short_description_shows_helpful_message(self):
        for short_text in ["", "chat app", "Python CLI tool"]:
            res = generate_project_readme(short_text)
            self.assertFalse(res["success"])
            self.assertTrue(res["too_short"])
            self.assertIn("at least", res["error"].lower())

    def test_generates_all_sections_and_easy_to_find_placeholders(self):
        desc = (
            "Built a student attendance tracker using Python and SQLite. "
            "Supports CSV attendance import and generates daily absence summaries."
        )
        res = generate_project_readme(desc, project_title="Attendance Tracker")
        self.assertTrue(res["success"])
        md = res["markdown"]

        for heading in [
            "# Attendance Tracker",
            "## Overview",
            "## Features",
            "## Tech Stack",
            "## Setup",
            "## Usage",
            "## Screenshots",
            "## Future Work",
        ]:
            self.assertIn(heading, md)

        self.assertGreaterEqual(len(res["placeholders"]), 5)
        self.assertTrue(all(p.startswith("[TODO:") for p in res["placeholders"]))
        self.assertIn("[TODO:", md)

    def test_does_not_invent_unmentioned_technologies_or_features(self):
        desc = (
            "Developed a personal expense CLI tracker in Python with SQLite storage. "
            "Logs daily expenses and exports monthly totals."
        )
        res = generate_project_readme(desc, project_title="Expense CLI")
        self.assertTrue(res["success"])
        self.assertEqual(res["detected_technologies"], ["Python", "SQLite"])

        md = res["markdown"]
        for unmentioned in ["React", "Docker", "Kubernetes", "MongoDB", "PostgreSQL", "AWS", "Flask"]:
            self.assertNotIn(unmentioned, md)

        self.assertEqual(len(res["extracted_features"]), 2)
        self.assertIn("Logs daily expenses and exports monthly totals.", res["extracted_features"])

    def test_missing_tech_stack_uses_placeholder_instead_of_inventing(self):
        desc = "Created an interactive study planner that organizes exam deadlines and daily revision blocks."
        res = generate_project_readme(desc)
        self.assertTrue(res["success"])
        self.assertEqual(res["detected_technologies"], [])
        self.assertIn("[TODO: Project Title]", res["markdown"])
        self.assertIn("[TODO: List the programming languages, frameworks, and tools used]", res["markdown"])

    def test_extract_resume_projects_returns_projects(self):
        resume_text = """
        Projects
        Developed a Campus Placement Tracker using Python, Flask, and SQLite supporting student application status updates.
        """
        projects = extract_resume_projects(resume_text)
        self.assertGreaterEqual(len(projects), 1)
        self.assertIn("Campus Placement Tracker", projects[0]["title"])

    def test_routes_and_template_provide_picker_copy_and_download(self):
        template = (REPO_ROOT / "templates" / "project_readme.html").read_text(encoding="utf-8")
        self.assertIn('id="resumeProjectSelect"', template)
        self.assertIn('id="projectDescriptionInput"', template)
        self.assertIn('id="btnCopyReadme"', template)
        self.assertIn('id="btnDownloadReadme"', template)
        self.assertIn("README.md", template)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/project-readme", analysis_py)
        self.assertIn("/api/project-readme/generate", analysis_py)
        self.assertIn("/api/project-readme/download", analysis_py)


def test_project_readme_api_generates_and_downloads_markdown(client):
    payload = {
        "project_title": "Study Planner",
        "description": (
            "Built a study planner in Python that organizes daily revision tasks and exam deadlines."
        ),
    }

    generated = client.post("/api/project-readme/generate", json=payload)
    assert generated.status_code == 200
    assert generated.get_json()["success"] is True
    assert "# Study Planner" in generated.get_json()["markdown"]

    downloaded = client.post(
        "/api/project-readme/download",
        json={"markdown": generated.get_json()["markdown"]},
    )
    assert downloaded.status_code == 200
    assert "text/markdown" in downloaded.content_type
    assert 'filename="README.md"' in downloaded.headers["Content-Disposition"]
    assert downloaded.get_data(as_text=True) == generated.get_json()["markdown"]


if __name__ == "__main__":
    unittest.main()
