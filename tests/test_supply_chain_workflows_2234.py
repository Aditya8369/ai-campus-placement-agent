"""Tests for GitHub Actions SHA pinning, least-privilege permissions, Dependabot, and Scorecard (#2234)."""

import pathlib
import re
import unittest

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"
DEPENDABOT_PATH = REPO_ROOT / ".github" / "dependabot.yml"

SHA_PIN_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}$")
ACTION_USES_COMMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}\s+#\s*v\d+")


def _iter_steps_uses(workflow_data: dict):
    """Yield every `uses` string across all jobs and steps in a parsed workflow."""
    jobs = workflow_data.get("jobs") or {}
    for job_name, job_def in jobs.items():
        if isinstance(job_def, dict) and "uses" in job_def:
            yield job_name, job_def["uses"]
        for step in (job_def or {}).get("steps") or []:
            if isinstance(step, dict) and "uses" in step:
                yield job_name, step["uses"]


class TestSupplyChainWorkflowHardening2234(unittest.TestCase):
    """Verify commit-SHA pinning, minimal permissions, Dependabot, and Scorecard SARIF upload."""

    def test_all_workflows_parse_as_valid_yaml_and_declare_minimal_top_level_permissions(self):
        workflow_files = sorted(WORKFLOWS_DIR.glob("*.yml"))
        self.assertGreaterEqual(len(workflow_files), 10)

        for wf_path in workflow_files:
            with self.subTest(workflow=wf_path.name):
                data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
                self.assertIsInstance(data, dict)
                self.assertIn("permissions", data, f"{wf_path.name} must declare explicit top-level permissions")
                perms = data["permissions"]
                self.assertNotEqual(perms, "write-all", f"{wf_path.name} must not grant write-all")
                self.assertIsInstance(perms, dict, f"{wf_path.name} should declare explicit scoped permissions map")
                # Workflow-level defaults must be strictly read-only
                for scope, level in perms.items():
                    self.assertEqual(
                        level,
                        "read",
                        f"{wf_path.name} top-level scope {scope!r} should be read-only (got {level!r})",
                    )

                # Job-level permissions (when elevated) must never grant contents: write or write-all
                for job_name, job_def in (data.get("jobs") or {}).items():
                    if isinstance(job_def, dict) and "permissions" in job_def:
                        job_perms = job_def["permissions"]
                        self.assertNotEqual(job_perms, "write-all")
                        if isinstance(job_perms, dict):
                            self.assertNotEqual(
                                job_perms.get("contents"),
                                "write",
                                f"{wf_path.name}:{job_name} unnecessarily grants contents: write",
                            )

    def test_every_third_party_action_is_pinned_to_40_char_commit_sha(self):
        workflow_files = sorted(WORKFLOWS_DIR.glob("*.yml"))
        total_actions = 0

        for wf_path in workflow_files:
            raw_text = wf_path.read_text(encoding="utf-8")
            data = yaml.safe_load(raw_text)
            for job_name, uses_ref in _iter_steps_uses(data):
                # Local ./actions/... references are repository-local; external actions require 40-char SHA
                if str(uses_ref).startswith("./"):
                    continue
                total_actions += 1
                self.assertRegex(
                    uses_ref,
                    SHA_PIN_RE,
                    f"{wf_path.name} ({job_name}) uses unpinned action reference: {uses_ref}",
                )

            # Verify Dependabot-friendly version comments accompany pinned SHAs in YAML text
            for line in raw_text.splitlines():
                stripped = line.strip()
                if stripped.startswith(("uses:", "- uses:")):
                    val = stripped.split("uses:", 1)[1].strip()
                    if not val.startswith("./"):
                        self.assertRegex(
                            val,
                            ACTION_USES_COMMENT_RE,
                            f"{wf_path.name} missing '# vX...' comment for Dependabot tracking: {val}",
                        )

        self.assertGreater(total_actions, 50)

    def test_scorecard_workflow_configured_and_publishes_sarif_to_code_scanning(self):
        scorecard_path = WORKFLOWS_DIR / "scorecard.yml"
        self.assertTrue(scorecard_path.is_file(), "Missing .github/workflows/scorecard.yml")
        text = scorecard_path.read_text(encoding="utf-8")
        data = yaml.safe_load(text)

        # PyYAML interprets `on:` as boolean True
        triggers = data.get(True) or data.get("on") or {}
        self.assertIn("schedule", triggers)
        self.assertIn("branch_protection_rule", triggers)
        self.assertIn("push", triggers)

        analysis_job = data["jobs"]["analysis"]
        job_perms = analysis_job["permissions"]
        self.assertEqual(job_perms.get("security-events"), "write")
        self.assertEqual(job_perms.get("id-token"), "write")
        self.assertEqual(job_perms.get("contents"), "read")

        uses_refs = [u for _, u in _iter_steps_uses(data)]
        self.assertTrue(any(u.startswith("ossf/scorecard-action@") for u in uses_refs))
        self.assertTrue(any(u.startswith("github/codeql-action/upload-sarif@") for u in uses_refs))
        self.assertIn("results_format: sarif", text)
        self.assertIn("sarif_file: results.sarif", text)
        self.assertIn("publish_results: true", text)

    def test_dependabot_remains_enabled_for_github_actions(self):
        data = yaml.safe_load(DEPENDABOT_PATH.read_text(encoding="utf-8"))
        ecosystems = {entry.get("package-ecosystem"): entry for entry in data.get("updates", [])}
        self.assertIn("github-actions", ecosystems)
        self.assertEqual(ecosystems["github-actions"].get("directory"), "/")
        self.assertEqual(ecosystems["github-actions"]["schedule"]["interval"], "weekly")


if __name__ == "__main__":
    unittest.main()
