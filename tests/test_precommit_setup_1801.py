import ast
import json
import pathlib
import subprocess
import unittest
import yaml


REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_PREFIXES = ("node_modules/", "htmlcov/", "uploads/", "backups/", ".zap/", "tests/fixtures/")
BIN_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".db",
    ".pyc", ".woff", ".woff2", ".zip", ".svg", ".ttf", ".eot", ".webp",
}


class PreCommitSetupIssue1801Tests(unittest.TestCase):
    def test_precommit_config_has_formatter_linter_whitespace_and_secret_scanner(self):
        cfg_path = REPO_ROOT / ".pre-commit-config.yaml"
        self.assertTrue(cfg_path.exists(), ".pre-commit-config.yaml must exist")

        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        hook_ids = []
        for repo in data.get("repos", []):
            for hook in repo.get("hooks", []):
                hook_ids.append(hook.get("id"))

        # Formatter
        self.assertIn("black", hook_ids)
        self.assertIn("isort", hook_ids)
        # Linter
        self.assertIn("flake8", hook_ids)
        # Trailing whitespace & hygiene
        self.assertIn("trailing-whitespace", hook_ids)
        self.assertIn("end-of-file-fixer", hook_ids)
        self.assertIn("check-yaml", hook_ids)
        self.assertIn("check-merge-conflict", hook_ids)
        self.assertIn("debug-statements", hook_ids)
        # Secret scanners
        self.assertIn("gitleaks", hook_ids)
        self.assertIn("detect-private-key", hook_ids)

    def test_contributing_md_documents_precommit_setup_and_secret_checks(self):
        contrib = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for expected in (
            "pre-commit install",
            "pre-commit run --all-files",
            "trailing-whitespace",
            "gitleaks",
            "black",
            "flake8",
        ):
            self.assertIn(expected, contrib)

    def test_ci_workflow_valid_yaml_and_runs_precommit_hooks(self):
        ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
        ci_text = ci_path.read_text(encoding="utf-8")
        parsed = yaml.safe_load(ci_text)
        self.assertIsInstance(parsed, dict)
        self.assertIn("jobs", parsed)
        self.assertIn("pre-commit", parsed["jobs"])
        self.assertIn("lint", parsed["jobs"])
        self.assertIn("matrix-testing", parsed["jobs"])

        pre_commit_steps = parsed["jobs"]["pre-commit"]["steps"]
        joined_runs = "\n".join(step.get("run", "") for step in pre_commit_steps)
        for hook in (
            "pre-commit run trailing-whitespace --all-files",
            "pre-commit run end-of-file-fixer --all-files",
            "pre-commit run check-yaml --all-files",
            "pre-commit run detect-private-key --all-files",
            "pre-commit run gitleaks --all-files",
        ):
            self.assertIn(hook, joined_runs)

    def test_existing_repo_files_clean_on_whitespace_eof_bom_and_python_syntax(self):
        tracked = subprocess.check_output(
            ["git", "ls-files"],
            cwd=str(REPO_ROOT),
            text=True,
        ).splitlines()

        tw_violations = []
        eof_violations = []
        bom_violations = []
        syntax_errors = []

        for rel in tracked:
            if rel.startswith(SKIP_PREFIXES):
                continue
            p = REPO_ROOT / rel
            if not p.is_file() or p.suffix.lower() in BIN_EXTS:
                continue
            raw = p.read_bytes()
            if b"\x00" in raw:
                continue
            if raw.startswith(b"\xef\xbb\xbf"):
                bom_violations.append(rel)
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue

            if any(line.endswith((" ", "\t")) for line in text.splitlines()):
                tw_violations.append(rel)
            if text and (not text.endswith("\n") or text.endswith("\n\n")):
                eof_violations.append(rel)

            if p.suffix == ".py":
                try:
                    ast.parse(text, filename=rel)
                except SyntaxError as exc:
                    syntax_errors.append(f"{rel}:{exc.lineno}: {exc.msg}")
            elif rel.startswith("data/") and p.suffix == ".json":
                json.loads(text)

        self.assertEqual(bom_violations, [], f"Files with UTF-8 BOM: {bom_violations[:10]}")
        self.assertEqual(tw_violations, [], f"Trailing whitespace violations: {tw_violations[:10]}")
        self.assertEqual(eof_violations, [], f"EOF newline violations: {eof_violations[:10]}")
        self.assertEqual(syntax_errors, [], f"Python syntax errors: {syntax_errors[:10]}")


if __name__ == "__main__":
    unittest.main()
