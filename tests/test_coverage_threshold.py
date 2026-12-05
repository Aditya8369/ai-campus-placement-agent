from pathlib import Path
import tempfile
import unittest

from utils.coverage_summary import (
    evaluate_coverage,
    main as coverage_main,
    read_threshold_from_coveragerc,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_coverage_xml(line_rate: float, covered: int, valid: int) -> str:
    return f"""<?xml version="1.0" ?>
<coverage version="7.4" lines-valid="{valid}" lines-covered="{covered}" line-rate="{line_rate}">
  <packages>
    <package name="utils" line-rate="{line_rate}">
      <classes/>
    </package>
  </packages>
</coverage>
"""


class CoverageThresholdTests(unittest.TestCase):
    def test_coveragerc_excludes_tests_and_generated_files_and_sets_threshold(self):
        rc_path = REPO_ROOT / ".coveragerc"
        self.assertTrue(rc_path.is_file())
        rc_text = rc_path.read_text(encoding="utf-8")
        self.assertIn("tests/*", rc_text)
        self.assertIn("build/*", rc_text)
        self.assertIn("dist/*", rc_text)
        self.assertIn("fail_under", rc_text)

        threshold = read_threshold_from_coveragerc(rc_path)
        self.assertGreaterEqual(threshold, 50.0)

    def test_dropping_coverage_below_threshold_fails_check(self):
        passing_xml = _make_coverage_xml(0.65, 650, 1000)
        res_pass = evaluate_coverage(passing_xml, threshold=60.0)
        self.assertTrue(res_pass["passed"])
        self.assertEqual(res_pass["coverage_pct"], 65.0)
        self.assertIn("PASS", res_pass["markdown"])

        # Removing tests for a module drops coverage to 45% -> fails check
        failing_xml = _make_coverage_xml(0.45, 450, 1000)
        res_fail = evaluate_coverage(failing_xml, threshold=60.0)
        self.assertFalse(res_fail["passed"])
        self.assertEqual(res_fail["coverage_pct"], 45.0)
        self.assertIn("FAIL", res_fail["markdown"])

        with tempfile.TemporaryDirectory() as tmpdir:
            xml_path = Path(tmpdir) / "coverage.xml"
            summary_path = Path(tmpdir) / "summary.md"
            xml_path.write_text(failing_xml, encoding="utf-8")
            exit_code = coverage_main([
                "--xml", str(xml_path),
                "--threshold", "60",
                "--output", str(summary_path),
            ])
            self.assertEqual(exit_code, 1)
            self.assertIn("45.0%", summary_path.read_text(encoding="utf-8"))

    def test_ci_workflow_and_readme_badge_exist(self):
        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("--cov-config=.coveragerc", ci_yml)
        self.assertIn("utils/coverage_summary.py", ci_yml)
        self.assertIn("Publish Coverage Summary to Pull Request", ci_yml)
        self.assertIn("pull-requests: write", ci_yml)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("coverage", readme.lower())
        self.assertIn("img.shields.io/badge/coverage", readme)
        self.assertIn(".coveragerc", readme)


if __name__ == "__main__":
    unittest.main()
