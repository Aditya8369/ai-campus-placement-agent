"""
Coverage Threshold Gate & PR Summary Generator (scripts/check_coverage.py)
==========================================================================
Reads Cobertura `coverage.xml` and `[tool.coverage.report].fail_under` from
`pyproject.toml`, generates a Markdown summary for GitHub Actions / PR comments,
and exits with status 1 if coverage drops below the configured threshold.
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional


def read_threshold_from_pyproject(pyproject_path: str = "pyproject.toml") -> float:
    """Read `fail_under` from [tool.coverage.report] in pyproject.toml."""
    if not os.path.exists(pyproject_path):
        return 65.0
    with open(pyproject_path, "r", encoding="utf-8") as fh:
        content = fh.read()
    section_match = re.search(
        r"\[tool\.coverage\.report\](.*?)(?:\n\[|\Z)", content, re.DOTALL
    )
    if not section_match:
        return 65.0
    val_match = re.search(r"fail_under\s*=\s*([0-9]+(?:\.[0-9]+)?)", section_match.group(1))
    return float(val_match.group(1)) if val_match else 65.0


def parse_coverage_xml(xml_path: str) -> Dict[str, Any]:
    """Parse line coverage stats and per-module percentages from coverage.xml."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    line_rate = float(root.attrib.get("line-rate", 0.0))
    lines_valid = int(root.attrib.get("lines-valid", 0))
    lines_covered = int(root.attrib.get("lines-covered", 0))
    total_pct = round(line_rate * 100.0, 2)

    modules: List[Dict[str, Any]] = []
    for cls in root.findall(".//class"):
        filename = cls.attrib.get("filename") or cls.attrib.get("name") or "unknown"
        rate = float(cls.attrib.get("line-rate", 0.0))
        modules.append({
            "filename": filename,
            "pct": round(rate * 100.0, 1),
        })
    modules.sort(key=lambda m: (m["pct"], m["filename"]))

    return {
        "total_pct": total_pct,
        "lines_covered": lines_covered,
        "lines_valid": lines_valid,
        "lowest_modules": modules[:5],
    }


def build_summary_markdown(stats: Dict[str, Any], threshold: float) -> str:
    passed = stats["total_pct"] >= threshold
    status_label = "PASS" if passed else "FAIL"
    lines = [
        "### Test Coverage Summary",
        "",
        f"| Metric | Value |",
        f"|---|---|",
        f"| Status | **{status_label}** |",
        f"| Line Coverage | **{stats['total_pct']:.2f}%** ({stats['lines_covered']} / {stats['lines_valid']} lines) |",
        f"| Minimum Threshold | **{threshold:.2f}%** (configured in `pyproject.toml`) |",
        "",
    ]
    if stats["lowest_modules"]:
        lines.append("**Lowest-Covered Modules:**")
        lines.append("")
        lines.append("| Module | Coverage |")
        lines.append("|---|---|")
        for mod in stats["lowest_modules"]:
            lines.append(f"| `{mod['filename']}` | {mod['pct']:.1f}% |")
        lines.append("")
    return "\n".join(lines)


def evaluate_coverage(
    xml_path: str,
    pyproject_path: str = "pyproject.toml",
    threshold_override: Optional[float] = None,
    summary_out: Optional[str] = None,
) -> tuple[bool, str, Dict[str, Any]]:
    threshold = (
        float(threshold_override)
        if threshold_override is not None
        else read_threshold_from_pyproject(pyproject_path)
    )
    stats = parse_coverage_xml(xml_path)
    markdown = build_summary_markdown(stats, threshold)
    passed = stats["total_pct"] >= threshold

    if summary_out:
        with open(summary_out, "w", encoding="utf-8") as fh:
            fh.write(markdown)

    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        with open(gh_summary, "a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")

    return passed, markdown, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Check coverage threshold and emit PR summary.")
    parser.add_argument("--xml", default="coverage.xml", help="Path to coverage.xml")
    parser.add_argument("--pyproject", default="pyproject.toml", help="Path to pyproject.toml")
    parser.add_argument("--threshold", type=float, default=None, help="Optional threshold override")
    parser.add_argument("--summary-out", default="coverage-summary.md", help="Markdown summary path")
    args = parser.parse_args()

    passed, markdown, stats = evaluate_coverage(
        xml_path=args.xml,
        pyproject_path=args.pyproject,
        threshold_override=args.threshold,
        summary_out=args.summary_out,
    )
    print(markdown)
    if not passed:
        print(
            f"ERROR: Coverage {stats['total_pct']:.2f}% is below threshold {read_threshold_from_pyproject(args.pyproject):.2f}%.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
