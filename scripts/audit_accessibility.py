#!/usr/bin/env python3
"""
CLI Runner for Automated Accessibility Gate (#2320).
====================================================
Audits the five main application pages (`home`, `upload`, `results`, `interview`,
`tracker`) with seeded SQLite fixtures using axe-core (Playwright Chromium), fails
on any unbaselined `serious` or `critical` violation, and writes Markdown summary
output to `$GITHUB_STEP_SUMMARY` or `--summary-file`.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from typing import Optional, Sequence

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.a11y_ci_runner import (  # noqa: E402
    format_a11y_markdown_summary,
    run_live_accessibility_audit,
    save_a11y_baseline,
)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run axe accessibility audit on main application pages.")
    parser.add_argument(
        "--baseline",
        default=str(REPO_ROOT / ".accessibility-baseline.json"),
        help="Path to `.accessibility-baseline.json` with tracked issue links.",
    )
    parser.add_argument(
        "--axe-path",
        default=str(REPO_ROOT / "node_modules" / "axe-core" / "axe.min.js"),
        help="Path to local `axe.min.js` bundle.",
    )
    parser.add_argument(
        "--allow-fallback",
        action="store_true",
        help="Allow deterministic HTML accessibility fallback when Playwright/axe-core is absent.",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="Record serious/critical findings in the baseline file (requires --issue-url).",
    )
    parser.add_argument(
        "--issue-url",
        default="",
        help="Issue tracker URL assigned to new baseline entries when updating baseline.",
    )
    parser.add_argument(
        "--summary-file",
        default=os.environ.get("GITHUB_STEP_SUMMARY", ""),
        help="Destination file for Markdown job summary.",
    )
    parser.add_argument(
        "--report",
        default="",
        help="Optional JSON report output file.",
    )
    args = parser.parse_args(argv)

    baseline_path = pathlib.Path(args.baseline)
    axe_path = pathlib.Path(args.axe_path)

    result = run_live_accessibility_audit(
        baseline_path=baseline_path,
        axe_script_path=axe_path,
        allow_fallback=args.allow_fallback,
    )

    if args.update_baseline:
        written = save_a11y_baseline(
            baseline_path,
            result["all_violations"],
            default_issue_url=args.issue_url,
        )
        print(f"Updated {baseline_path} with {written} tracked entries.")
        result = run_live_accessibility_audit(
            baseline_path=baseline_path,
            axe_script_path=axe_path,
            allow_fallback=args.allow_fallback,
        )

    summary_md = format_a11y_markdown_summary(
        result["page_results"],
        result["partitioned"],
        engine=result["engine"],
    )
    print(summary_md)

    if args.summary_file:
        target = pathlib.Path(args.summary_file)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(summary_md)

    if args.report:
        report_payload = {
            "passed": result["passed"],
            "engine": result["engine"],
            "pages_audited": result["pages_audited"],
            "failing_count": result["failing_count"],
            "baselined_count": result["baselined_count"],
            "informational_count": result["informational_count"],
            "page_results": result["page_results"],
            "partitioned": result["partitioned"],
        }
        pathlib.Path(args.report).write_text(
            json.dumps(report_payload, indent=2) + "\n", encoding="utf-8"
        )

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
