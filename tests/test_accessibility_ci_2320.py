"""
Tests for Automated Accessibility CI Gate & Baseline Tracking (#2320).
======================================================================
Verifies:
- All 5 main pages (`home`, `upload`, `results`, `interview`, `tracker`) are configured.
- Axe-core normalization and serious/critical gating (`serious` and `critical` fail;
  `moderate` and `minor` remain informational).
- Baseline file validation requires explicit `issue_url` links on every entry.
- Markdown job summary includes page statuses, itemized failing serious/critical
  violations, and clickable baseline issue links.
- Dedicated workflow `.github/workflows/accessibility-ci.yml` triggers ONLY when
  `templates/**` or `static/**` (plus baseline/workflow) change, uses SHA-pinned actions,
  and executes `scripts/audit_accessibility.py`.
- Runs live fallback/axe fixture audit when Flask is installed.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.a11y_ci_runner import (  # noqa: E402
    FAILING_IMPACTS,
    MAIN_A11Y_PAGES,
    A11yViolation,
    format_a11y_markdown_summary,
    load_a11y_baseline,
    normalize_axe_results,
    partition_a11y_violations,
    save_a11y_baseline,
)

_HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestAccessibilityCiRunner2320(unittest.TestCase):
    """Unit tests for axe normalization, severity gating, baseline validation, and summaries."""

    def test_main_pages_include_home_upload_results_interview_and_tracker(self) -> None:
        keys = [spec[0] for spec in MAIN_A11Y_PAGES]
        self.assertEqual(keys, ["home", "upload", "results", "interview", "tracker"])

    def test_axe_normalization_serious_and_critical_fail_while_moderate_is_informational(self) -> None:
        raw_axe = {
            "violations": [
                {
                    "id": "label",
                    "impact": "critical",
                    "help": "Form elements must have labels",
                    "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/label",
                    "nodes": [{"target": ["#resumeInput"], "failureSummary": "Element has no label"}],
                },
                {
                    "id": "color-contrast",
                    "impact": "serious",
                    "help": "Elements must meet minimum color contrast ratio",
                    "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/color-contrast",
                    "nodes": [{"target": [".muted-badge"], "failureSummary": "Contrast 2.8:1 < 4.5:1"}],
                },
                {
                    "id": "region",
                    "impact": "moderate",
                    "help": "All page content should be contained by landmarks",
                    "nodes": [{"target": ["footer"], "failureSummary": "Content outside landmark"}],
                },
            ]
        }

        violations = normalize_axe_results(
            raw_axe, page_key="upload", route="/#analyzeForm", template_name="index.html"
        )
        self.assertEqual(len(violations), 3)
        self.assertEqual(FAILING_IMPACTS, frozenset({"serious", "critical"}))

        partitioned = partition_a11y_violations(violations, {"schema_version": "1.0", "entries": []})
        self.assertEqual([v["rule_id"] for v in partitioned["failing"]], ["label", "color-contrast"])
        self.assertEqual([v["rule_id"] for v in partitioned["informational"]], ["region"])

    def test_baseline_requires_issue_links_and_tracks_known_issues(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_baseline = pathlib.Path(tmpdir) / "bad.json"
            bad_baseline.write_text(
                json.dumps({
                    "schema_version": "1.0",
                    "entries": [
                        {
                            "page": "home",
                            "rule_id": "color-contrast",
                            "impact": "serious",
                            "target": ".hero-note",
                        }
                    ],
                }),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_a11y_baseline(bad_baseline)

            good_baseline = pathlib.Path(tmpdir) / "good.json"
            vs = [
                A11yViolation(
                    page="results",
                    route="/dashboard/fixture_a11y_1",
                    template="dashboard.html",
                    rule_id="label",
                    impact="critical",
                    target="#coverLetterCompanyInput",
                    summary="Legacy input missing label",
                ),
                A11yViolation(
                    page="interview",
                    route="/interview/fixture_a11y_1",
                    template="interview.html",
                    rule_id="aria-valid-attr",
                    impact="serious",
                    target="#micBtn",
                    summary="New broken ARIA attribute",
                ),
            ]
            written = save_a11y_baseline(
                good_baseline,
                vs[:1],
                default_issue_url="https://github.com/deepikagandla74/ai-campus-placement-agent/issues/2320",
            )
            self.assertEqual(written, 1)
            loaded = load_a11y_baseline(good_baseline)
            partitioned = partition_a11y_violations(vs, loaded)

            self.assertEqual(len(partitioned["baselined"]), 1)
            self.assertEqual(
                partitioned["baselined"][0]["issue_url"],
                "https://github.com/deepikagandla74/ai-campus-placement-agent/issues/2320",
            )
            self.assertEqual(len(partitioned["failing"]), 1)
            self.assertEqual(partitioned["failing"][0]["rule_id"], "aria-valid-attr")

            summary = format_a11y_markdown_summary(
                [
                    {"page": "results", "route": "/dashboard/fixture_a11y_1", "template": "dashboard.html", "status_code": 200},
                    {"page": "interview", "route": "/interview/fixture_a11y_1", "template": "interview.html", "status_code": 200},
                ],
                partitioned,
            )
            self.assertIn("**FAIL**", summary)
            self.assertIn("aria-valid-attr", summary)
            self.assertIn("https://github.com/deepikagandla74/ai-campus-placement-agent/issues/2320", summary)


class TestAccessibilityWorkflowAndBaselineFiles2320(unittest.TestCase):
    """Validates repository baseline file, workflow path filters, and guarded live audit."""

    def test_baseline_file_entries_have_valid_issue_links(self) -> None:
        baseline_file = REPO_ROOT / ".accessibility-baseline.json"
        self.assertTrue(baseline_file.exists())
        data = load_a11y_baseline(baseline_file)
        self.assertGreaterEqual(len(data["entries"]), 1)
        for entry in data["entries"]:
            self.assertTrue(entry["issue_url"].startswith("https://"))

    def test_workflow_runs_only_on_template_and_static_changes_with_axe(self) -> None:
        wf_path = REPO_ROOT / ".github" / "workflows" / "accessibility-ci.yml"
        self.assertTrue(wf_path.exists())
        wf_text = wf_path.read_text(encoding="utf-8")

        self.assertIn("'templates/**'", wf_text)
        self.assertIn("'static/**'", wf_text)
        self.assertIn("axe-core", wf_text)
        self.assertIn("scripts/audit_accessibility.py", wf_text)
        self.assertIn(".accessibility-baseline.json", wf_text)
        self.assertIn("GITHUB_STEP_SUMMARY", wf_text)
        self.assertNotIn("actions/checkout@v", wf_text)
        self.assertIn("contents: read", wf_text)

        try:
            import yaml
            parsed = yaml.safe_load(wf_text)
            on_block = parsed.get("on") or parsed.get(True)
            push_paths = set(on_block["push"]["paths"])
            pr_paths = set(on_block["pull_request"]["paths"])
            self.assertIn("templates/**", push_paths)
            self.assertIn("static/**", push_paths)
            self.assertIn("templates/**", pr_paths)
            self.assertIn("static/**", pr_paths)
            self.assertNotIn("**", push_paths)
        except ImportError:
            pass

    @unittest.skipUnless(_HAS_FLASK, "Flask runtime required to render main pages with fixtures")
    def test_live_main_pages_fixture_audit(self) -> None:
        from utils.a11y_ci_runner import run_live_accessibility_audit

        res = run_live_accessibility_audit(
            baseline_path=REPO_ROOT / ".accessibility-baseline.json",
            allow_fallback=True,
        )
        self.assertEqual(res["pages_audited"], 5)
        self.assertEqual([p["page"] for p in res["page_results"]], ["home", "upload", "results", "interview", "tracker"])


if __name__ == "__main__":
    unittest.main()
