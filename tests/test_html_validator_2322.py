"""
Tests for HTML Validation & Baseline Job (#2322).
=================================================
Covers:
- Detection of duplicate IDs, missing form labels, unclosed tags, stray closing tags,
  and missing image alt attributes.
- Strict rule that duplicate IDs and missing form labels can NEVER be suppressed by
  `.html-validator-baseline.json` and always fail the job.
- Baseline tracking of known legacy issues and regression failure when count exceeds baseline.
- Job summary Markdown output with template names for every route.
- CI workflow wiring and key template hygiene.
"""

from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.html_validator import (  # noqa: E402
    NEVER_BASELINED_RULES,
    build_markdown_summary,
    load_baseline,
    partition_violations_with_baseline,
    save_baseline,
    validate_html_document,
)

_HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestHtmlValidatorEngine(unittest.TestCase):
    """Validates HTML5 structural, ID, label, and alt rules."""

    def test_valid_html_passes_cleanly(self) -> None:
        html = """<!doctype html>
<html lang="en">
  <head><title>Valid Page</title></head>
  <body>
    <main>
      <h1>Profile</h1>
      <form>
        <div class="form-floating">
          <input type="text" id="fullName" name="full_name">
          <label for="fullName">Full Name</label>
        </div>
        <label>Role <input type="text" name="role"></label>
        <select id="branchSelect" aria-label="Branch"><option value="CSE">CSE</option></select>
        <textarea aria-labelledby="notesHeading" name="notes"></textarea>
        <span id="notesHeading">Additional Notes</span>
        <input type="hidden" name="csrf_token" value="tok">
        <input type="submit" value="Save">
      </form>
      <img src="/static/logo.png" alt="Campus Logo">
      <img src="/static/decor.png" aria-hidden="true">
      <svg viewBox="0 0 10 10"><path d="M0 0 L10 10"></path></svg>
    </main>
  </body>
</html>"""
        violations = validate_html_document(html, page_name="/valid", template_name="valid.html")
        self.assertEqual(violations, [])

    def test_catches_duplicate_ids_missing_labels_unclosed_tags_and_missing_alt(self) -> None:
        broken = """<!doctype html>
<html lang="en">
  <head><title>Broken</title></head>
  <body>
    <div id="heroCard">First</div>
    <section>
      <div id="heroCard">Duplicate</div>
      <form>
        <input type="text" id="orphanInput" name="orphan">
        <select name="orphanSelect"><option>1</option></select>
        <input type="submit">
      </form>
      <div class="unclosed-wrapper">
        <span>Mismatched</p>
      <img src="/static/banner.png">
    </section>
  </body>
</html>"""
        violations = validate_html_document(
            broken, page_name="/broken", template_name="broken.html"
        )
        rules = [v.rule_id for v in violations]
        self.assertIn("duplicate-id", rules)
        self.assertEqual(rules.count("missing-form-label"), 3)
        self.assertIn("stray-end-tag", rules)
        self.assertIn("unclosed-tag", rules)
        self.assertIn("missing-alt-text", rules)

    def test_duplicate_ids_and_missing_labels_cannot_be_baselined(self) -> None:
        html = """<!doctype html>
<html lang="en">
  <head><title>Baseline Test</title></head>
  <body>
    <div id="dupBox">A</div>
    <div id="dupBox">B</div>
    <form><input type="text" id="unlabeledField"></form>
    <div><p>Open paragraph</div>
    <img src="/static/photo.png">
  </body>
</html>"""
        violations = validate_html_document(html, page_name="/p", template_name="sample.html")

        with tempfile.TemporaryDirectory() as tmpdir:
            baseline_path = pathlib.Path(tmpdir) / ".html-validator-baseline.json"
            written = save_baseline(baseline_path, violations)
            # Only unclosed <p> and missing <img alt> are written to baseline
            saved_data = load_baseline(baseline_path)
            saved_rules = {e["rule_id"] for e in saved_data["entries"]}
            self.assertNotIn("duplicate-id", saved_rules)
            self.assertNotIn("missing-form-label", saved_rules)
            self.assertEqual(written, len(saved_data["entries"]))

            # Even if someone manually edits baseline to include duplicate-id/missing-form-label,
            # partitioning still refuses to suppress them.
            saved_data["entries"].append({
                "template": "sample.html",
                "rule_id": "duplicate-id",
                "detail_key": "id=dupBox",
                "count": 5,
            })
            saved_data["entries"].append({
                "template": "sample.html",
                "rule_id": "missing-form-label",
                "detail_key": "control:input:unlabeledField",
                "count": 5,
            })

            failing, baselined = partition_violations_with_baseline(violations, saved_data)
            failing_rules = {v.rule_id for v in failing}
            self.assertEqual(failing_rules, NEVER_BASELINED_RULES)
            self.assertTrue(len(baselined) >= 2)

    def test_markdown_summary_includes_template_names_and_counts(self) -> None:
        page_results = [
            {
                "route": "/login",
                "template": "login.html",
                "status_code": 200,
                "failing": [],
                "baselined": [],
            },
            {
                "route": "/interview/fixture_analysis_1",
                "template": "interview.html",
                "status_code": 200,
                "failing": [
                    {
                        "rule_id": "duplicate-id",
                        "line": 312,
                        "message": "Duplicate id='difficultyDescriptionNote'",
                    }
                ],
                "baselined": [
                    {"rule_id": "unclosed-tag", "line": 1545, "message": "Unclosed <h3>"}
                ],
            },
        ]
        md = build_markdown_summary(page_results)
        self.assertIn("**FAIL**", md)
        self.assertIn("`login.html`", md)
        self.assertIn("`interview.html`", md)
        self.assertIn("Duplicate id='difficultyDescriptionNote'", md)
        self.assertIn("Pages Validated:** 2", md)


class TestBaselineWorkflowAndTemplatesContract(unittest.TestCase):
    """Checks baseline file validity, CI workflow config, and rendered fixture integration."""

    def test_baseline_file_and_ci_workflow_configuration(self) -> None:
        baseline_file = REPO_ROOT / ".html-validator-baseline.json"
        self.assertTrue(baseline_file.exists(), "Baseline file .html-validator-baseline.json must exist")
        data = json.loads(baseline_file.read_text(encoding="utf-8"))
        self.assertEqual(
            set(data.get("rules_never_baselined") or []),
            {"duplicate-id", "missing-form-label"},
        )
        for entry in data.get("entries") or []:
            self.assertNotIn(entry.get("rule_id"), NEVER_BASELINED_RULES)

        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("html-validation:", ci_yml)
        self.assertIn("scripts/validate_html.py", ci_yml)
        self.assertIn(".html-validator-baseline.json", ci_yml)
        self.assertIn("GITHUB_STEP_SUMMARY", ci_yml)
        self.assertNotIn("actions/checkout@v", ci_yml)

    def test_repaired_templates_have_no_unconditional_duplicate_ids_or_missing_labels(self) -> None:
        for tpl in ("profile.html", "applications.html", "academic_questions_guide.html"):
            raw = (REPO_ROOT / "templates" / tpl).read_text(encoding="utf-8")
            import re
            stripped = re.sub(r"\{%.*?%\}", "", raw, flags=re.S)
            stripped = re.sub(r"\{\{.*?\}\}", "x", stripped, flags=re.S)
            vs = [
                v
                for v in validate_html_document(stripped, page_name=tpl, template_name=tpl)
                if v.rule_id in NEVER_BASELINED_RULES
            ]
            self.assertEqual(vs, [], f"{tpl} has unexpected violations: {vs}")

    @unittest.skipUnless(_HAS_FLASK, "Flask runtime required to render fixture pages end-to-end")
    def test_fixture_runner_validates_key_pages_cleanly(self) -> None:
        from scripts.validate_html import render_and_validate_key_pages

        res = render_and_validate_key_pages(
            baseline_path=REPO_ROOT / ".html-validator-baseline.json"
        )
        self.assertGreaterEqual(res["pages_validated"], 10)
        summary = build_markdown_summary(res["page_results"])
        self.assertIn("`index.html`", summary)
        self.assertIn("`dashboard.html`", summary)
        self.assertIn("`interview.html`", summary)
        self.assertTrue(
            res["passed"],
            f"HTML validation failed with {res['failing_count']} issues:\n{summary}",
        )


if __name__ == "__main__":
    unittest.main()
