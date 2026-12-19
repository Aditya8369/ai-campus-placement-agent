"""Tests for Issue #2227: Contributor Makefile Targets & Documentation."""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HAS_MAKE = shutil.which("make") is not None


class TestMakefile2227(unittest.TestCase):
    def test_makefile_declares_required_targets_and_ci_commands(self):
        makefile = REPO_ROOT / "Makefile"
        self.assertTrue(makefile.is_file(), "Missing root Makefile")
        text = makefile.read_text(encoding="utf-8")

        for target in ("help", "setup", "run", "test", "lint", "clean"):
            self.assertRegex(text, rf"(?m)^{target}:", f"Missing target '{target}:' in Makefile")

        # Recipe lines must use real tabs (no accidental 4-space recipe indentation)
        in_recipe = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if re.match(r"^[A-Za-z0-9_.-]+:", line):
                in_recipe = True
                continue
            if not line.strip():
                in_recipe = False
                continue
            if in_recipe and line.startswith(" "):
                self.fail(f"Makefile line {lineno} uses spaces instead of TAB in recipe: {line!r}")

        # Verify test & lint targets match CI commands
        self.assertIn("requirements-lock.txt", text)
        self.assertIn("--require-hashes", text)
        self.assertIn("-m pytest -v", text)
        self.assertIn("RATE_LIMIT_ENABLED=false", text)
        self.assertIn("--select=E9,F63,F7,F82", text)
        self.assertIn("black --check .", text)
        self.assertIn("scripts/clean_local_artifacts.py --apply", text)
        self.assertIn("app.py", text)

        # Cross-check against .github/workflows/ci.yml
        ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics", ci_text)
        self.assertIn("black --check .", ci_text)
        self.assertIn("pytest -v", ci_text)

    def test_readme_and_contributing_document_all_makefile_targets(self):
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        contrib = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for doc_name, text in (("README.md", readme), ("CONTRIBUTING.md", contrib)):
            for cmd in ("make setup", "make run", "make test", "make lint", "make clean"):
                self.assertIn(cmd, text, f"{cmd!r} missing from {doc_name}")
        # Existing manual commands remain documented in README
        self.assertIn("pip install -r requirements.txt", readme)
        self.assertIn("python app.py", readme)
        self.assertIn("python -m pytest", readme)

    @unittest.skipUnless(HAS_MAKE, "GNU make binary required for dry-run verification")
    def test_make_help_and_dry_runs_succeed(self):
        help_res = subprocess.run(
            ["make", "help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        for target in ("setup", "run", "test", "lint", "clean"):
            self.assertIn(target, help_res.stdout)
            dry_res = subprocess.run(
                ["make", "-n", target],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(dry_res.returncode, 0, f"make -n {target} failed: {dry_res.stderr}")


if __name__ == "__main__":
    unittest.main()
