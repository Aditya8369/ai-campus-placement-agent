"""
Trivy Ignore Allow-List Validator & Report Summarizer (#2230)
==============================================================
Validates documented container vulnerability exemptions in ``.trivyignore.yaml``
(requiring ``id``, ``package``, ``reason``, and unexpired ``expiry``), renders a
standard Trivy ``--ignorefile`` text file, and summarizes Trivy JSON scan output
for workflow summaries and artifacts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

_VALID_ID_RE = re.compile(
    r"^(?:CVE-\d{4}-\d{4,}|GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}|DLA-\d+-\d+|DSA-\d+-\d+|TEMP-[A-Za-z0-9_-]+)$",
    re.IGNORECASE,
)
_PLACEHOLDER_REASONS = frozenset({"todo", "tbd", "n/a", "na", "none", "ignore", "temporary", "fix later"})
_ALLOWED_SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})
DEFAULT_MAX_WAIVER_DAYS = 180


def _parse_iso_date(raw_date: Any) -> Optional[date]:
    if isinstance(raw_date, datetime):
        return raw_date.date()
    if isinstance(raw_date, date):
        return raw_date
    text = str(raw_date or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def validate_trivy_ignore_file(
    ignore_path: Path,
    *,
    today: Optional[date] = None,
    max_waiver_days: int = DEFAULT_MAX_WAIVER_DAYS,
) -> Tuple[List[Dict[str, str]], List[str]]:
    """
    Validate ``.trivyignore.yaml`` entries and return ``(normalized_entries, errors)``.
    """
    errors: List[str] = []
    if not ignore_path.is_file():
        return [], [f"Missing Trivy ignore file: {ignore_path}"]

    try:
        loaded = yaml.safe_load(ignore_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [], [f"Failed parsing YAML in {ignore_path}: {exc}"]

    if loaded is None:
        return [], [f"{ignore_path} is empty; expected mapping with 'ignored_vulnerabilities' key."]
    if not isinstance(loaded, dict) or "ignored_vulnerabilities" not in loaded:
        return [], [f"{ignore_path} must contain top-level 'ignored_vulnerabilities' list."]

    raw_entries = loaded["ignored_vulnerabilities"]
    if raw_entries is None:
        raw_entries = []
    if not isinstance(raw_entries, list):
        return [], [f"'ignored_vulnerabilities' in {ignore_path} must be a list."]

    ref_today = today or datetime.now(timezone.utc).date()
    normalized: List[Dict[str, str]] = []
    seen_ids = set()

    for idx, entry in enumerate(raw_entries):
        prefix = f"ignored_vulnerabilities[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: expected mapping entry, got {type(entry).__name__}")
            continue

        vuln_id = str(entry.get("id") or "").strip()
        package = str(entry.get("package") or "").strip()
        reason = re.sub(r"\s+", " ", str(entry.get("reason") or "")).strip()
        expiry_raw = entry.get("expiry")
        severity = str(entry.get("severity") or "").strip().upper()

        if not vuln_id or not _VALID_ID_RE.match(vuln_id):
            errors.append(f"{prefix}.id: invalid or missing vulnerability ID {vuln_id!r}")
        elif vuln_id.upper() in seen_ids:
            errors.append(f"{prefix}.id: duplicate ignore entry for {vuln_id!r}")
        else:
            seen_ids.add(vuln_id.upper())

        if not package:
            errors.append(f"{prefix}.package: affected package name is required.")

        if not reason or len(reason) < 15 or reason.lower() in _PLACEHOLDER_REASONS:
            errors.append(
                f"{prefix}.reason: detailed justification (>= 15 chars, non-placeholder) is required."
            )

        parsed_expiry = _parse_iso_date(expiry_raw)
        if parsed_expiry is None:
            errors.append(f"{prefix}.expiry: must be a valid YYYY-MM-DD date (got {expiry_raw!r}).")
        else:
            if parsed_expiry < ref_today:
                errors.append(
                    f"{prefix}.expiry: waiver for {vuln_id or prefix} expired on {parsed_expiry.isoformat()}."
                )
            elif max_waiver_days > 0 and parsed_expiry > ref_today + timedelta(days=max_waiver_days):
                errors.append(
                    f"{prefix}.expiry: waiver expiry {parsed_expiry.isoformat()} exceeds {max_waiver_days}-day limit."
                )

        if severity and severity not in _ALLOWED_SEVERITIES:
            errors.append(f"{prefix}.severity: invalid severity {severity!r}")

        if not errors or parsed_expiry is not None:
            normalized.append(
                {
                    "id": vuln_id,
                    "package": package,
                    "reason": reason,
                    "expiry": parsed_expiry.isoformat() if parsed_expiry else str(expiry_raw or ""),
                    "severity": severity,
                }
            )

    return normalized, errors


def render_trivy_ignorefile(entries: List[Dict[str, str]], output_path: Path) -> Path:
    """Render validated entries into Trivy CLI plain-text ``--ignorefile`` syntax."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Auto-generated by scripts/validate_trivy_ignore.py from .trivyignore.yaml",
    ]
    for item in entries:
        lines.append(f"# package={item['package']} | reason={item['reason']}")
        lines.append(f"{item['id']} exp:{item['expiry']}")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output_path


def summarize_trivy_json(report_path: Path) -> Dict[str, Any]:
    """Parse a Trivy JSON report and extract severity counts and unignored findings."""
    if not report_path.is_file():
        raise FileNotFoundError(f"Trivy report file not found: {report_path}")

    data = json.loads(report_path.read_text(encoding="utf-8"))
    results = data.get("Results") or []
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "UNKNOWN": 0}
    findings: List[Dict[str, str]] = []

    for res in results:
        target = str(res.get("Target") or "")
        for vuln in res.get("Vulnerabilities") or []:
            sev = str(vuln.get("Severity") or "UNKNOWN").upper()
            counts[sev] = counts.get(sev, 0) + 1
            findings.append(
                {
                    "target": target,
                    "id": str(vuln.get("VulnerabilityID") or ""),
                    "package": str(vuln.get("PkgName") or ""),
                    "installed_version": str(vuln.get("InstalledVersion") or ""),
                    "fixed_version": str(vuln.get("FixedVersion") or "No upstream fix yet"),
                    "severity": sev,
                    "title": str(vuln.get("Title") or "").strip()[:100],
                }
            )

    high_critical = [f for f in findings if f["severity"] in ("HIGH", "CRITICAL")]
    md_lines = [
        "### Container Trivy Vulnerability Scan Summary",
        f"- **Artifact**: `{data.get('ArtifactName', 'unknown')}`",
        f"- **Critical**: {counts['CRITICAL']} | **High**: {counts['HIGH']} | **Medium**: {counts['MEDIUM']} | **Low**: {counts['LOW']}",
        "",
    ]
    if high_critical:
        md_lines.extend(
            [
                "| Severity | Vulnerability | Package | Installed | Fixed Version | Target |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for item in high_critical[:50]:
            md_lines.append(
                f"| {item['severity']} | {item['id']} | {item['package']} | {item['installed_version']} | {item['fixed_version']} | `{item['target']}` |"
            )
    else:
        md_lines.append("No unignored **HIGH** or **CRITICAL** vulnerabilities detected.")

    return {
        "counts": counts,
        "total_findings": len(findings),
        "high_critical_count": len(high_critical),
        "high_critical_findings": high_critical,
        "markdown": "\n".join(md_lines) + "\n",
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate .trivyignore.yaml allow-list or summarize a Trivy JSON report"
    )
    parser.add_argument(
        "--ignore-yaml",
        type=Path,
        default=REPO_ROOT / ".trivyignore.yaml",
        help="Path to .trivyignore.yaml allow-list",
    )
    parser.add_argument(
        "--render-ignorefile",
        type=Path,
        default=None,
        help="Optional output path for rendered Trivy CLI --ignorefile",
    )
    parser.add_argument(
        "--summarize-report",
        type=Path,
        default=None,
        help="Path to Trivy JSON report to summarize",
    )
    parser.add_argument(
        "--summary-out",
        type=Path,
        default=None,
        help="Optional Markdown file path to write the Trivy report summary",
    )
    args = parser.parse_args(argv)

    entries, errors = validate_trivy_ignore_file(args.ignore_yaml)
    if errors:
        for err in errors:
            print(f"[ERROR] {err}", file=sys.stderr)
        return 1

    if args.render_ignorefile:
        out_ignore = render_trivy_ignorefile(entries, args.render_ignorefile)
        print(f"Validated {len(entries)} Trivy ignore entry/entries -> {out_ignore}")
    else:
        print(f"Validated {len(entries)} Trivy ignore entry/entries in {args.ignore_yaml}")

    if args.summarize_report:
        summary = summarize_trivy_json(args.summarize_report)
        if args.summary_out:
            args.summary_out.parent.mkdir(parents=True, exist_ok=True)
            args.summary_out.write_text(summary["markdown"], encoding="utf-8")
        print(summary["markdown"])

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
