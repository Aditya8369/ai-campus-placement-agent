"""Tests for Stylelint config, unused CSS audit report, dynamic allowlist, and CI (#2311)."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
HAS_LOCAL_STYLELINT = bool(shutil.which("npm")) and (
    REPO_ROOT / "node_modules" / ".bin" / "stylelint"
).exists()


class TestCssAuditAndStylelint2311(unittest.TestCase):
    """Validates Stylelint configuration, CSS hygiene, allowlisting, and reporting."""

    def test_stylelint_config_package_json_and_ci_wiring(self) -> None:
        stylelint_cfg = json.loads(
            (REPO_ROOT / ".stylelintrc.json").read_text(encoding="utf-8")
        )
        rules = stylelint_cfg.get("rules") or {}
        self.assertTrue(rules, ".stylelintrc.json must configure rules")
        for expected_rule in (
            "block-no-empty",
            "color-no-invalid-hex",
            "declaration-block-no-duplicate-properties",
            "no-duplicate-selectors",
            "property-no-unknown",
            "unit-no-unknown",
        ):
            self.assertIn(expected_rule, rules)

        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("stylelint", pkg.get("devDependencies") or {})
        self.assertIn("lint:css", pkg.get("scripts") or {})
        self.assertIn("stylelint", pkg["scripts"]["lint:css"])

        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("css-lint-and-audit:", ci_yml)
        self.assertIn("npm run lint:css", ci_yml)
        self.assertIn("scripts/audit_unused_css.py", ci_yml)
        self.assertIn("--fail-on-unused", ci_yml)
        self.assertIn("unused-css-report", ci_yml)

    def test_dynamic_class_allowlist_covers_runtime_patterns(self) -> None:
        from utils.css_audit import _match_allowlist_token, load_css_allowlist

        allowlist = load_css_allowlist(REPO_ROOT / ".css-unused-allowlist.json")
        self.assertGreaterEqual(len(allowlist["patterns"]), 5)

        for dynamic_cls in (
            "priority-high",
            "priority-medium",
            "priority-low",
            "badge-note-technical",
            "badge-note-company-preparation",
            "hide-skill-highlights",
            "hide-number-highlights",
            "hide-verb-highlights",
            "stage-badge-interview",
            "strength-bar-strong",
            "strength-badge-medium",
        ):
            self.assertIsNotNone(
                _match_allowlist_token(dynamic_cls, is_id=False, allowlist=allowlist),
                f"Dynamic class {dynamic_cls!r} must be covered by .css-unused-allowlist.json",
            )

    def test_repo_stylesheets_pass_unused_and_syntax_audit(self) -> None:
        from utils.css_audit import audit_css_usage, format_css_audit_markdown

        report = audit_css_usage(REPO_ROOT)
        self.assertEqual(report["syntax_errors"], [], "CSS syntax/brace errors detected")
        self.assertEqual(report["empty_blocks"], [], "Empty CSS blocks detected")
        self.assertEqual(
            report["duplicate_root_selectors"],
            [],
            "Duplicate root-level CSS selectors detected",
        )
        self.assertEqual(
            report["unallowlisted_unused_count"],
            0,
            f"Un-allowlisted unused CSS selectors remain: {report['unallowlisted_selectors']}",
        )
        self.assertTrue(report["passed"])
        self.assertGreater(report["allowlisted_dynamic_count"], 0)

        markdown = format_css_audit_markdown(report)
        self.assertIn("CSS Selector Usage & Hygiene Report — PASSED", markdown)
        self.assertIn("Allowlisted Dynamic", markdown)

    def test_audit_detects_synthetic_unused_and_malformed_css(self) -> None:
        from utils.css_audit import audit_css_usage

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            css_dir = tmp / "css"
            css_dir.mkdir()
            (css_dir / "sample.css").write_text(
                ".completely-unused-rule-xyz { color: red; }\n"
                ".empty-block-xyz {}\n"
                ".unclosed-block-xyz { color: blue;\n",
                encoding="utf-8",
            )

            report = audit_css_usage(
                REPO_ROOT,
                css_dir=css_dir,
                allowlist_path=REPO_ROOT / ".css-unused-allowlist.json",
            )
            self.assertFalse(report["passed"])
            self.assertEqual(len(report["syntax_errors"]), 1)
            self.assertEqual(len(report["empty_blocks"]), 1)
            unused_selectors = [u["selector"] for u in report["unallowlisted_selectors"]]
            self.assertIn(".completely-unused-rule-xyz", unused_selectors)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "scripts" / "audit_unused_css.py"),
                    "--css-dir",
                    str(css_dir),
                    "--fail-on-unused",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)

    def test_cli_generates_json_and_markdown_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            json_out = tmp / "report.json"
            md_out = tmp / "report.md"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "scripts" / "audit_unused_css.py"),
                    "--report",
                    str(json_out),
                    "--markdown",
                    str(md_out),
                    "--fail-on-unused",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)
            payload = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(payload["passed"])
            self.assertEqual(payload["unallowlisted_unused_count"], 0)
            self.assertIn("Allowlisted Dynamic", md_out.read_text(encoding="utf-8"))

    def test_committed_report_and_key_page_screenshots_exist(self) -> None:
        report_md = REPO_ROOT / "docs" / "UNUSED_CSS_REPORT.md"
        self.assertTrue(report_md.exists())
        self.assertGreater(report_md.stat().st_size, 500)

        shots_dir = REPO_ROOT / "docs" / "screenshots" / "css-cleanup-2311"
        for name in ("home.png", "login.png", "dashboard.png", "interview.png", "notes.png"):
            shot = shots_dir / name
            self.assertTrue(shot.exists(), f"Missing screenshot {shot}")
            self.assertGreater(shot.stat().st_size, 10_000, f"Screenshot too small: {shot}")

    @unittest.skipUnless(HAS_LOCAL_STYLELINT, "Stylelint binary not installed in local environment")
    def test_stylelint_passes_via_npm_lint_css(self) -> None:
        proc = subprocess.run(
            ["npm", "run", "lint:css"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + "\n" + proc.stderr)


if __name__ == "__main__":
    unittest.main()
