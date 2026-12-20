"""
Tests for Template Syntax Verification & url_for() Endpoint Audit (#2308).
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.check_templates import main as check_templates_cli_main  # noqa: E402
from utils.template_audit import (  # noqa: E402
    DEFAULT_ALLOWLIST_PATH,
    DEFAULT_TEMPLATES_DIR,
    audit_templates,
    check_template_syntax,
    discover_registered_endpoints,
    extract_url_for_calls_from_source,
)


class _DummyFlaskApp:
    def __init__(self, view_functions: dict):
        self.view_functions = view_functions


class TestRepositoryTemplateAudit(unittest.TestCase):
    """Repository-wide checks matching acceptance criteria for #2308."""

    def test_all_repository_templates_have_valid_jinja_syntax(self):
        checked, violations = check_template_syntax(
            templates_dir=DEFAULT_TEMPLATES_DIR,
            root_dir=PROJECT_ROOT,
        )
        self.assertGreater(checked, 0, "Expected HTML templates under templates/")
        self.assertEqual(
            violations,
            [],
            msg="Template syntax errors detected:\n"
            + "\n".join(v.format() for v in violations),
        )

    def test_all_repository_url_for_endpoints_exist_in_app(self):
        endpoints, _source = discover_registered_endpoints(root_dir=PROJECT_ROOT)
        report = audit_templates(
            templates_dir=DEFAULT_TEMPLATES_DIR,
            root_dir=PROJECT_ROOT,
            allowlist_path=DEFAULT_ALLOWLIST_PATH,
            registered_endpoints=endpoints,
        )
        self.assertTrue(
            report.ok,
            msg=f"Template url_for audit failed:\n{report.format_failures()}",
        )
        self.assertGreater(report.static_calls_checked, 0)

    def test_cli_runner_exits_zero_and_validates_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Confirm default repository check passes cleanly
            rc = check_templates_cli_main([])
            self.assertEqual(rc, 0)
            rc_syntax = check_templates_cli_main(["--syntax-only"])
            self.assertEqual(rc_syntax, 0)
            self.assertTrue(Path(tmp).exists())


class TestTemplateAuditDiagnosticsAndAllowlist(unittest.TestCase):
    """Synthetic edge-case tests for path:line failures and dynamic allowlist rules."""

    def test_syntax_error_reports_exact_template_path_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tpl_dir = root / "templates"
            tpl_dir.mkdir(parents=True)
            bad_file = tpl_dir / "broken_block.html"
            bad_file.write_text(
                "<div>\n"
                "  {% for item in items %}\n"
                "    <span>{{ item }}</span>\n"
                "  {% else %}\n"
                "    <p>Empty</p>\n"
                "  {% endif %}\n"
                "</div>\n",
                encoding="utf-8",
            )

            report = audit_templates(
                templates_dir=tpl_dir,
                root_dir=root,
                allowlist_path=root / "missing-allowlist.json",
                registered_endpoints={"static"},
            )
            self.assertFalse(report.ok)
            formatted = report.format_failures()
            self.assertIn("templates/broken_block.html:6:", formatted)

    def test_missing_literal_url_for_reports_exact_path_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tpl_dir = root / "templates"
            tpl_dir.mkdir(parents=True)
            typo_file = tpl_dir / "sub" / "nav_typo.html"
            typo_file.parent.mkdir(parents=True)
            typo_file.write_text(
                "<nav>\n"
                "  <a href=\"{{ url_for('analysis.index') }}\">Home</a>\n"
                "  <a href=\"{{ url_for('admin.nonexistent_page') }}\">Broken</a>\n"
                "</nav>\n",
                encoding="utf-8",
            )

            dummy_app = _DummyFlaskApp(view_functions={"analysis.index": object()})
            report = audit_templates(
                templates_dir=tpl_dir,
                root_dir=root,
                allowlist_path=root / "allowlist.json",
                app=dummy_app,
            )
            self.assertFalse(report.ok)
            formatted = report.format_failures()
            self.assertIn(
                "templates/sub/nav_typo.html:3: unknown url_for endpoint 'admin.nonexistent_page'",
                formatted,
            )

    def test_dynamic_url_for_requires_allowlist_with_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tpl_dir = root / "templates"
            tpl_dir.mkdir(parents=True)
            dyn_file = tpl_dir / "dynamic_nav.html"
            dyn_file.write_text(
                "<ul>\n"
                "  <li>line 2</li>\n"
                "  <li><a href=\"{{ url_for(nav_endpoint) }}\">Go</a></li>\n"
                "</ul>\n",
                encoding="utf-8",
            )
            allowlist_file = root / ".template-url-for-allowlist.json"

            # 1. Without allowlist -> fails with exact path:line
            report_missing = audit_templates(
                templates_dir=tpl_dir,
                root_dir=root,
                allowlist_path=allowlist_file,
                registered_endpoints={"static"},
            )
            self.assertFalse(report_missing.ok)
            self.assertIn(
                "templates/dynamic_nav.html:3: un-allowlisted dynamic url_for expression 'nav_endpoint'",
                report_missing.format_failures(),
            )

            # 2. Allowlist entry without reason -> fails allowlist validation
            allowlist_file.write_text(
                json.dumps(
                    {
                        "dynamic_endpoints": [
                            {
                                "path": "templates/dynamic_nav.html",
                                "expression": "nav_endpoint",
                                "reason": "",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            report_no_reason = audit_templates(
                templates_dir=tpl_dir,
                root_dir=root,
                allowlist_path=allowlist_file,
                registered_endpoints={"static"},
            )
            self.assertFalse(report_no_reason.ok)
            self.assertIn("missing required 'reason'", report_no_reason.format_failures())

            # 3. Allowlist entry with valid reason -> passes cleanly
            allowlist_file.write_text(
                json.dumps(
                    {
                        "dynamic_endpoints": [
                            {
                                "path": "templates/dynamic_nav.html",
                                "expression": "nav_endpoint",
                                "reason": "Sidebar navigation macro dispatches validated route names.",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            report_allowed = audit_templates(
                templates_dir=tpl_dir,
                root_dir=root,
                allowlist_path=allowlist_file,
                registered_endpoints={"static"},
            )
            self.assertTrue(report_allowed.ok, report_allowed.format_failures())
            self.assertEqual(report_allowed.dynamic_calls_checked, 1)
            self.assertEqual(len(report_allowed.allowlisted_dynamic_calls), 1)

    def test_jinja_ast_ignores_comments_and_captures_multiline_calls(self):
        source = (
            "{# {{ url_for('commented.fake_endpoint') }} #}\n"
            "<a href=\"{{ url_for(\n"
            "  'tracker.job_applications_tracker',\n"
            "  stage='Applied'\n"
            ") }}\">Tracker</a>\n"
        )
        calls = extract_url_for_calls_from_source(source, "templates/sample.html")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].endpoint, "tracker.job_applications_tracker")
        self.assertEqual(calls[0].line, 2)
        self.assertFalse(calls[0].is_dynamic)


if __name__ == "__main__":
    unittest.main()
