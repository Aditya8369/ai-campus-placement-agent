#!/usr/bin/env python3
"""CLI runner for CSS selector usage audit & unused-rule reporting (#2311).

Generates JSON and Markdown reports listing CSS selectors that match no
template or script, enforces the dynamic class name allowlist, and checks
stylesheet brace balance and empty blocks.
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

from utils.css_audit import audit_css_usage, format_css_audit_markdown  # noqa: E402


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run the CSS selector usage audit and write requested report artifacts."""
    parser = argparse.ArgumentParser(
        description="Audit CSS selectors against templates and scripts with dynamic allowlisting."
    )
    parser.add_argument(
        "--css-dir",
        default=str(REPO_ROOT / "static" / "css"),
        help="Directory containing CSS stylesheets.",
    )
    parser.add_argument(
        "--allowlist",
        default=str(REPO_ROOT / ".css-unused-allowlist.json"),
        help="Path to dynamic class name allowlist JSON.",
    )
    parser.add_argument(
        "--report",
        default="",
        help="Optional output path for JSON audit report.",
    )
    parser.add_argument(
        "--markdown",
        default="",
        help="Optional output path for Markdown audit report.",
    )
    parser.add_argument(
        "--summary-file",
        default=os.environ.get("GITHUB_STEP_SUMMARY", ""),
        help="Optional Markdown summary append target (e.g., GITHUB_STEP_SUMMARY).",
    )
    parser.add_argument(
        "--fail-on-unused",
        action="store_true",
        help="Exit with code 1 if any un-allowlisted unused selector or syntax error is found.",
    )
    args = parser.parse_args(argv)

    report = audit_css_usage(
        REPO_ROOT,
        css_dir=pathlib.Path(args.css_dir),
        allowlist_path=pathlib.Path(args.allowlist),
    )
    markdown = format_css_audit_markdown(report)
    print(markdown)

    if args.report:
        out_json = pathlib.Path(args.report)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.markdown:
        out_md = pathlib.Path(args.markdown)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(markdown, encoding="utf-8")

    if args.summary_file:
        summary_target = pathlib.Path(args.summary_file)
        summary_target.parent.mkdir(parents=True, exist_ok=True)
        with summary_target.open("a", encoding="utf-8") as fh:
            fh.write(markdown)

    if args.fail_on_unused and not report["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
