import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent


class TestContributingAndTemplates(unittest.TestCase):
    def test_contributing_guide_covers_setup_branches_commits_and_levels(self):
        content = (ROOT_DIR / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("requirements.txt", content)
        self.assertIn(".env.example", content)
        self.assertIn("python app.py", content)
        self.assertIn("pytest", content)
        self.assertIn("feat/", content)
        self.assertIn("Conventional Commit", content)
        self.assertIn("good first issue", content)
        self.assertIn("level:", content.lower())

    def test_both_issue_templates_exist_with_frontmatter(self):
        issue_dir = ROOT_DIR / ".github" / "ISSUE_TEMPLATE"
        bug = (issue_dir / "bug_report.md").read_text(encoding="utf-8")
        feat = (issue_dir / "feature_request.md").read_text(encoding="utf-8")
        self.assertTrue((issue_dir / "config.yml").is_file())

        for tpl in (bug, feat):
            self.assertTrue(tpl.startswith("---"))
            self.assertIn("name:", tpl)
            self.assertIn("about:", tpl)

    def test_pull_request_template_has_tests_screenshots_and_issue_checklist(self):
        pr_tpl = (ROOT_DIR / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
        self.assertIn("- [ ]", pr_tpl)
        self.assertIn("Closes #", pr_tpl)
        self.assertIn("Tests", pr_tpl)
        self.assertIn("Screenshots", pr_tpl)

    def test_readme_links_contributing_and_templates(self):
        readme = (ROOT_DIR / "README.md").read_text(encoding="utf-8")
        self.assertIn("CONTRIBUTING.md", readme)
        self.assertIn(".github/ISSUE_TEMPLATE/bug_report.md", readme)
        self.assertIn(".github/ISSUE_TEMPLATE/feature_request.md", readme)
        self.assertIn(".github/PULL_REQUEST_TEMPLATE.md", readme)


if __name__ == "__main__":
    unittest.main()
