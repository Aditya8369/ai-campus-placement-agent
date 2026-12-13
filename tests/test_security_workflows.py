from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent


class SecurityWorkflowsTests(unittest.TestCase):
    def test_dependabot_config_covers_pip_and_github_actions_weekly(self):
        dependabot_path = REPO_ROOT / ".github" / "dependabot.yml"
        self.assertTrue(dependabot_path.is_file(), "Missing .github/dependabot.yml")
        content = dependabot_path.read_text(encoding="utf-8")
        self.assertIn('package-ecosystem: "pip"', content)
        self.assertIn('package-ecosystem: "github-actions"', content)
        self.assertIn('interval: "weekly"', content)

    def test_codeql_workflow_runs_on_pr_and_weekly_schedule(self):
        codeql_path = REPO_ROOT / ".github" / "workflows" / "codeql.yml"
        self.assertTrue(codeql_path.is_file(), "Missing .github/workflows/codeql.yml")
        content = codeql_path.read_text(encoding="utf-8")
        self.assertIn("pull_request:", content)
        self.assertIn("schedule:", content)
        self.assertIn("cron:", content)
        self.assertIn("security-events: write", content)
        self.assertIn("github/codeql-action/init@", content)
        self.assertIn("github/codeql-action/analyze@", content)
        self.assertIn("python", content)

    def test_security_md_documents_secret_scanning_and_triage_notes(self):
        security_path = REPO_ROOT / "SECURITY.md"
        self.assertTrue(security_path.is_file(), "Missing SECURITY.md")
        content = security_path.read_text(encoding="utf-8").lower()
        self.assertIn("secret scanning", content)
        self.assertIn("push protection", content)
        self.assertIn("triage", content)
        self.assertIn("codeql", content)
        self.assertIn("dependabot", content)

    def test_readme_links_to_security_md(self):
        readme_path = REPO_ROOT / "README.md"
        self.assertTrue(readme_path.is_file(), "Missing README.md")
        content = readme_path.read_text(encoding="utf-8")
        self.assertIn("(SECURITY.md)", content)


if __name__ == "__main__":
    unittest.main()
