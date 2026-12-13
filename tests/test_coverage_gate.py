"""
Unit tests for CI coverage configuration, threshold enforcement, PR summary,
exclusions, README badge, and documentation.
"""

import os
import tempfile
import unittest

from scripts.check_coverage import evaluate_coverage, read_threshold_from_pyproject

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestCoverageGate(unittest.TestCase):
    def test_pyproject_excludes_tests_and_sets_threshold(self):
        pyproject_path = os.path.join(REPO_ROOT, "pyproject.toml")
        with open(pyproject_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("[tool.coverage.run]", content)
        self.assertIn("tests/*", content)
        self.assertIn("scripts/*", content)
        self.assertIn("htmlcov/*", content)
        self.assertIn("[tool.coverage.report]", content)
        threshold = read_threshold_from_pyproject(pyproject_path)
        self.assertGreaterEqual(threshold, 50.0)

    def test_lowering_coverage_below_threshold_fails_gate(self):
        passing_xml = (
            '<?xml version="1.0" ?>'
            '<coverage line-rate="0.72" lines-valid="100" lines-covered="72">'
            '<packages><package name="utils"><classes>'
            '<class name="a.py" filename="utils/a.py" line-rate="0.72"/>'
            '</classes></package></packages></coverage>'
        )
        failing_xml = (
            '<?xml version="1.0" ?>'
            '<coverage line-rate="0.48" lines-valid="100" lines-covered="48">'
            '<packages><package name="utils"><classes>'
            '<class name="a.py" filename="utils/a.py" line-rate="0.48"/>'
            '</classes></package></packages></coverage>'
        )
        pyproject_path = os.path.join(REPO_ROOT, "pyproject.toml")

        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-8") as p_file, \
             tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-8") as f_file, \
             tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as s_file:
            p_file.write(passing_xml)
            f_file.write(failing_xml)
            p_path, f_path, s_path = p_file.name, f_file.name, s_file.name

        try:
            ok_pass, md_pass, _ = evaluate_coverage(p_path, pyproject_path, summary_out=s_path)
            self.assertTrue(ok_pass)
            self.assertIn("**PASS**", md_pass)
            self.assertIn("72.00%", md_pass)

            ok_fail, md_fail, _ = evaluate_coverage(f_path, pyproject_path, summary_out=s_path)
            self.assertFalse(ok_fail)
            self.assertIn("**FAIL**", md_fail)
            self.assertIn("48.00%", md_fail)
        finally:
            for path in (p_path, f_path, s_path):
                if os.path.exists(path):
                    os.remove(path)

    def test_ci_pr_summary_readme_badge_and_guide_exist(self):
        with open(os.path.join(REPO_ROOT, ".github", "workflows", "ci.yml"), "r", encoding="utf-8") as f:
            ci = f.read()
        self.assertIn("scripts/check_coverage.py", ci)
        self.assertIn("Publish Coverage Summary on Pull Request", ci)
        self.assertIn("pull-requests: write", ci)

        with open(os.path.join(REPO_ROOT, "README.md"), "r", encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("Coverage Threshold", readme)
        self.assertIn("docs/COVERAGE_GUIDE.md", readme)

        with open(os.path.join(REPO_ROOT, "docs", "COVERAGE_GUIDE.md"), "r", encoding="utf-8") as f:
            guide = f.read()
        self.assertIn("fail_under", guide)


if __name__ == "__main__":
    unittest.main()
