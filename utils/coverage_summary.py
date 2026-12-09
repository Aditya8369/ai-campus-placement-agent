"""CI coverage threshold enforcer and Markdown PR summary generator."""

from __future__ import annotations

import argparse
import configparser
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional
import xml.etree.ElementTree as ET


DEFAULT_COVERAGERC = Path(__file__).resolve().parent.parent / ".coveragerc"


def read_threshold_from_coveragerc(config_path: Optional[Path] = None) -> float:
    """Read ``[report] fail_under`` from ``.coveragerc`` (defaulting to 60.0)."""
    env_override = os.getenv("COVERAGE_THRESHOLD")
    if env_override is not None and env_override.strip() != "":
        return float(env_override)

    path = Path(config_path) if config_path else DEFAULT_COVERAGERC
    if path.is_file():
        parser = configparser.ConfigParser()
        parser.read(path, encoding="utf-8")
        if parser.has_option("report", "fail_under"):
            return parser.getfloat("report", "fail_under")
    return 60.0


def parse_coverage_xml(xml_content: str) -> Dict[str, Any]:
    """Parse Cobertura ``coverage.xml`` content into overall and per-package stats."""
    root = ET.fromstring(xml_content)
    line_rate = float(root.attrib.get("line-rate", "0.0"))
    lines_valid = int(root.attrib.get("lines-valid", "0"))
    lines_covered = int(root.attrib.get("lines-covered", "0"))
    percentage = round(line_rate * 100.0, 1)

    packages: List[Dict[str, Any]] = []
    for pkg in root.findall("./packages/package"):
        pkg_name = pkg.attrib.get("name", "unknown")
        pkg_rate = round(float(pkg.attrib.get("line-rate", "0.0")) * 100.0, 1)
        packages.append({"name": pkg_name, "coverage_pct": pkg_rate})

    packages.sort(key=lambda p: p["name"])
    return {
        "coverage_pct": percentage,
        "lines_covered": lines_covered,
        "lines_valid": lines_valid,
        "packages": packages,
    }


def evaluate_coverage(
    xml_content: str,
    *,
    threshold: Optional[float] = None,
    config_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Evaluate coverage against ``threshold`` and build a Markdown summary."""
    target_threshold = (
        float(threshold)
        if threshold is not None
        else read_threshold_from_coveragerc(config_path=config_path)
    )
    stats = parse_coverage_xml(xml_content)
    passed = stats["coverage_pct"] >= target_threshold

    status_icon = "PASS" if passed else "FAIL"
    lines = [
        "### Test Coverage Summary",
        "",
        f"- **Status:** {status_icon} (`{stats['coverage_pct']:.1f}%` vs minimum `{target_threshold:.1f}%`)",
        f"- **Lines Covered:** `{stats['lines_covered']} / {stats['lines_valid']}`",
        "",
    ]
    if stats["packages"]:
        lines.extend([
            "| Package | Line Coverage |",
            "|---|---|",
        ])
        for pkg in stats["packages"]:
            lines.append(f"| `{pkg['name']}` | `{pkg['coverage_pct']:.1f}%` |")
        lines.append("")

    return {
        **stats,
        "threshold": target_threshold,
        "passed": passed,
        "markdown": "\n".join(lines),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check coverage XML against threshold and emit Markdown summary.")
    parser.add_argument("--xml", default="coverage.xml", help="Path to Cobertura coverage.xml")
    parser.add_argument("--config", default=str(DEFAULT_COVERAGERC), help="Path to .coveragerc")
    parser.add_argument("--threshold", type=float, default=None, help="Optional coverage threshold override")
    parser.add_argument("--summary-file", default=None, help="Optional file to append Markdown summary (e.g. GITHUB_STEP_SUMMARY)")
    parser.add_argument("--output", default=None, help="Optional file to write Markdown summary (e.g. coverage-summary.md)")
    args = parser.parse_args(argv)

    xml_path = Path(args.xml)
    if not xml_path.is_file():
        print(f"Coverage XML not found: {xml_path}", file=sys.stderr)
        return 1

    result = evaluate_coverage(
        xml_path.read_text(encoding="utf-8"),
        threshold=args.threshold,
        config_path=Path(args.config),
    )
    print(result["markdown"])

    if args.summary_file:
        with open(args.summary_file, "a", encoding="utf-8") as fh:
            fh.write(result["markdown"] + "\n")
    if args.output:
        Path(args.output).write_text(result["markdown"], encoding="utf-8")

    if not result["passed"]:
        print(
            f"Coverage {result['coverage_pct']:.1f}% is below required threshold {result['threshold']:.1f}%.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
