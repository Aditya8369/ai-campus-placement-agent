#!/usr/bin/env python3
"""
CI & Local Template Syntax + url_for() Endpoint Verification Script (#2308).
===========================================================================
Checks every HTML template under `templates/` for Jinja2 syntax errors and
verifies that every `url_for()` endpoint exists in the Flask app (or is an
explicitly allowlisted dynamic expression with a documented reason).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.template_audit import (  # noqa: E402
    DEFAULT_ALLOWLIST_PATH,
    DEFAULT_TEMPLATES_DIR,
    audit_templates,
    check_template_syntax,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify Jinja2 template syntax and url_for() endpoints."
    )
    parser.add_argument(
        "--templates-dir",
        type=Path,
        default=DEFAULT_TEMPLATES_DIR,
        help="Path to the templates directory (default: templates/).",
    )
    parser.add_argument(
        "--allowlist",
        type=Path,
        default=DEFAULT_ALLOWLIST_PATH,
        help="Path to the dynamic url_for allowlist JSON file.",
    )
    parser.add_argument(
        "--syntax-only",
        action="store_true",
        help="Only check Jinja2 template syntax without validating endpoints.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON summary.",
    )
    args = parser.parse_args(argv)

    if args.syntax_only:
        checked, syntax_errors = check_template_syntax(
            templates_dir=args.templates_dir,
            root_dir=PROJECT_ROOT,
        )
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": not syntax_errors,
                        "templates_checked": checked,
                        "syntax_violations": [v.format() for v in syntax_errors],
                    },
                    indent=2,
                )
            )
        elif syntax_errors:
            print("[FAIL] Template syntax errors detected:", file=sys.stderr)
            for err in syntax_errors:
                print(f"  - {err.format()}", file=sys.stderr)
        else:
            print(f"[PASS] All {checked} templates parsed cleanly with zero syntax errors.")
        return 1 if syntax_errors else 0

    report = audit_templates(
        templates_dir=args.templates_dir,
        root_dir=PROJECT_ROOT,
        allowlist_path=args.allowlist,
    )

    if args.json:
        payload = {
            "ok": report.ok,
            "templates_checked": report.templates_checked,
            "static_calls_checked": report.static_calls_checked,
            "dynamic_calls_checked": report.dynamic_calls_checked,
            "syntax_violations": [v.format() for v in report.syntax_violations],
            "endpoint_violations": [v.format() for v in report.endpoint_violations],
            "allowlist_errors": report.allowlist_errors,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Checked {report.templates_checked} templates, "
            f"{report.static_calls_checked} literal url_for() calls, and "
            f"{report.dynamic_calls_checked} dynamic url_for() calls."
        )
        if not report.ok:
            print("[FAIL] Template verification failed:", file=sys.stderr)
            for line in report.format_failures().splitlines():
                print(f"  - {line}", file=sys.stderr)
        else:
            print("[PASS] All template syntax and url_for() endpoint checks passed.")

    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
