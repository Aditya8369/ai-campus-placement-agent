#!/usr/bin/env python3
"""Dead code (Vulture) and dependency hygiene (Deptry) baseline checker (#1144).

Runs ``vulture`` and ``deptry`` in CI or locally, filters findings against tracked
baseline files (``.vulture-baseline.json`` and ``.deptry-baseline.json``), fails
only on NEW findings, and optionally writes a Markdown summary to ``GITHUB_STEP_SUMMARY``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VULTURE_BASELINE = PROJECT_ROOT / ".vulture-baseline.json"
DEFAULT_DEPTRY_BASELINE = PROJECT_ROOT / ".deptry-baseline.json"
DEFAULT_VULTURE_WHITELIST = PROJECT_ROOT / ".vulture-whitelist.py"

VULTURE_SCAN_PATHS: Tuple[str, ...] = (
    "agents",
    "blueprints",
    "db",
    "routes",
    "scripts",
    "services",
    "utils",
    "tests",
    "config.py",
    "gunicorn.conf.py",
    "seed.py",
    "test.py",
    "wsgi.py",
)

VULTURE_LINE_RE = re.compile(
    r"^(?P<path>.+?):(?P<line>\d+):\s+(?P<message>.+?)\s+\((?P<confidence>\d+)%\s+confidence(?:,\s+\d+\s+lines?)?\)$"
)
VULTURE_MSG_SYMBOL_RE = re.compile(r"^(?P<label>unused [a-z]+)\s+'(?P<symbol>[^']+)'")


def normalize_path(path_str: str) -> str:
    """Normalizes a filesystem path into a repository-relative POSIX string."""
    cleaned = str(path_str).replace("\\", "/").strip()
    if cleaned.startswith("./"):
        cleaned = cleaned[2:]
    root_prefix = str(PROJECT_ROOT).replace("\\", "/").rstrip("/") + "/"
    if cleaned.startswith(root_prefix):
        cleaned = cleaned[len(root_prefix) :]
    return cleaned


def normalize_vulture_kind(message: str) -> Tuple[str, str]:
    """Maps a raw Vulture finding message into a normalized ``(kind, symbol)`` tuple."""
    msg = message.strip()
    match = VULTURE_MSG_SYMBOL_RE.match(msg)
    if match:
        label = match.group("label").lower()
        symbol = match.group("symbol")
        if label in ("unused function", "unused method", "unused property"):
            return ("unused_callable", symbol)
        return (label.replace(" ", "_"), symbol)

    low = msg.lower()
    if low.startswith("unreachable code"):
        return ("unreachable_code", "")
    if low.startswith("unsatisfied"):
        return ("unsatisfied_condition", "")
    return ("other", msg)


def vulture_finding_key(entry: Dict[str, Any]) -> Tuple[str, str, str]:
    """Builds the line-invariant comparison key for a Vulture finding."""
    return (
        normalize_path(entry.get("path", "")),
        str(entry.get("kind", "")),
        str(entry.get("symbol", "")),
    )


def deptry_finding_key(entry: Dict[str, Any]) -> Tuple[str, str, str]:
    """Builds the line-invariant comparison key for a Deptry finding."""
    return (
        str(entry.get("rule", "")).upper(),
        str(entry.get("module", "")),
        normalize_path(entry.get("path", "")),
    )


def parse_vulture_output(
    stdout_text: str,
    ignore_prefixes: Tuple[str, ...] = ("tests/", ".vulture-whitelist.py"),
) -> List[Dict[str, Any]]:
    """Parses Vulture CLI stdout lines into structured, normalized finding dicts."""
    findings: List[Dict[str, Any]] = []
    for raw_line in stdout_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = VULTURE_LINE_RE.match(line)
        if not match:
            continue
        rel_path = normalize_path(match.group("path"))
        if any(rel_path.startswith(prefix) for prefix in ignore_prefixes):
            continue
        kind, symbol = normalize_vulture_kind(match.group("message"))
        findings.append(
            {
                "path": rel_path,
                "line": int(match.group("line")),
                "kind": kind,
                "symbol": symbol,
                "confidence": int(match.group("confidence")),
                "message": match.group("message").strip(),
            }
        )
    return findings


def parse_deptry_report(report_data: Any) -> List[Dict[str, Any]]:
    """Parses Deptry JSON output into structured finding dicts."""
    if not isinstance(report_data, list):
        return []
    findings: List[Dict[str, Any]] = []
    for item in report_data:
        if not isinstance(item, dict):
            continue
        err = item.get("error", {})
        if isinstance(err, dict):
            rule = str(err.get("code", "")).upper()
            message = str(err.get("message", ""))
        else:
            rule = str(err or item.get("error_code", "")).upper()
            message = str(item.get("message", ""))

        loc = item.get("location", {})
        if isinstance(loc, dict):
            file_path = normalize_path(str(loc.get("file", item.get("file", ""))))
            line = int(loc.get("line", 0) or 0)
        else:
            file_path = normalize_path(str(item.get("file", "")))
            line = int(item.get("line", 0) or 0)

        findings.append(
            {
                "rule": rule,
                "module": str(item.get("module", "")),
                "path": file_path,
                "line": line,
                "message": message,
            }
        )
    return findings


def load_baseline_entries(baseline_path: Path) -> List[Dict[str, Any]]:
    """Loads baseline entries from a JSON file, returning an empty list if absent."""
    if not baseline_path.is_file():
        return []
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    entries = data.get("entries", [])
    return entries if isinstance(entries, list) else []


def save_baseline_entries(
    baseline_path: Path,
    description: str,
    entries: Iterable[Dict[str, Any]],
    sort_key: Callable[[Dict[str, Any]], Tuple[str, ...]],
) -> None:
    """Writes deduplicated, deterministically sorted baseline entries to JSON."""
    seen: Dict[Tuple[str, ...], Dict[str, Any]] = {}
    for item in entries:
        seen[sort_key(item)] = item
    sorted_entries = sorted(seen.values(), key=sort_key)
    payload = {
        "version": "1.0",
        "description": description,
        "entries": sorted_entries,
    }
    baseline_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def filter_new_findings(
    findings: Sequence[Dict[str, Any]],
    baseline_entries: Sequence[Dict[str, Any]],
    key_fn: Callable[[Dict[str, Any]], Tuple[str, ...]],
) -> Tuple[List[Dict[str, Any]], int, List[Dict[str, Any]]]:
    """Compares live findings against baseline entries using line-invariant keys.

    Returns ``(new_findings, matched_baseline_count, resolved_baseline_entries)``.
    """
    baseline_keys = {key_fn(entry) for entry in baseline_entries}
    live_keys = {key_fn(item) for item in findings}

    new_findings = [item for item in findings if key_fn(item) not in baseline_keys]
    matched_count = len(findings) - len(new_findings)
    resolved_entries = [entry for entry in baseline_entries if key_fn(entry) not in live_keys]
    return new_findings, matched_count, resolved_entries


def run_vulture(
    project_root: Path = PROJECT_ROOT,
    whitelist_path: Path = DEFAULT_VULTURE_WHITELIST,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Executes Vulture across configured paths and returns ``(findings, error_message)``."""
    cmd = [sys.executable, "-m", "vulture", "--min-confidence", "60"]
    for rel in VULTURE_SCAN_PATHS:
        if (project_root / rel).exists():
            cmd.append(rel)
    if whitelist_path.is_file():
        cmd.append(str(whitelist_path))

    proc = runner(cmd, cwd=str(project_root), capture_output=True, text=True, check=False)
    stderr_text = (proc.stderr or "").strip()
    if proc.returncode not in (0, 1, 3) or "SyntaxError" in stderr_text or "No module named" in stderr_text:
        return [], f"vulture exited with code {proc.returncode}: {stderr_text or proc.stdout}"

    return parse_vulture_output(proc.stdout or ""), None


def run_deptry(
    project_root: Path = PROJECT_ROOT,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Executes Deptry JSON analysis and returns ``(findings, error_message)``."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        report_file = Path(tmp.name)

    try:
        cmd = [sys.executable, "-m", "deptry", ".", "--json-output", str(report_file)]
        proc = runner(cmd, cwd=str(project_root), capture_output=True, text=True, check=False)
        stderr_text = (proc.stderr or "").strip()
        if "No module named" in stderr_text or proc.returncode not in (0, 1):
            if not report_file.is_file() or report_file.stat().st_size == 0:
                return [], f"deptry exited with code {proc.returncode}: {stderr_text or proc.stdout}"

        if not report_file.is_file() or report_file.stat().st_size == 0:
            return [], None
        report_data = json.loads(report_file.read_text(encoding="utf-8"))
        return parse_deptry_report(report_data), None
    finally:
        if report_file.exists():
            report_file.unlink()


def format_step_summary(
    vulture_result: Optional[Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int, List[Dict[str, Any]]]],
    deptry_result: Optional[Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int, List[Dict[str, Any]]]],
) -> str:
    """Formats a human-readable Markdown summary for terminal output and GitHub Step Summary."""
    lines = ["## Dead Code & Dependency Hygiene Audit (Vulture & Deptry)", ""]

    if vulture_result is not None:
        all_v, new_v, matched_v, resolved_v = vulture_result
        status = "FAILED" if new_v else "PASSED"
        lines.extend(
            [
                f"### Vulture Dead Code Scan: {status}",
                f"- **Total findings**: `{len(all_v)}` | **Baselined**: `{matched_v}` | "
                f"**New findings**: `{len(new_v)}` | **Resolved since baseline**: `{len(resolved_v)}`",
                "",
            ]
        )
        if new_v:
            lines.append("| File | Line | Kind | Symbol | Confidence |")
            lines.append("|---|---:|---|---|---:|")
            for item in new_v[:50]:
                lines.append(
                    f"| `{item['path']}` | {item['line']} | `{item['kind']}` | "
                    f"`{item['symbol'] or '-'}` | {item['confidence']}% |"
                )
            lines.append("")

    if deptry_result is not None:
        all_d, new_d, matched_d, resolved_d = deptry_result
        status = "FAILED" if new_d else "PASSED"
        lines.extend(
            [
                f"### Deptry Dependency Scan: {status}",
                f"- **Total findings**: `{len(all_d)}` | **Baselined**: `{matched_d}` | "
                f"**New findings**: `{len(new_d)}` | **Resolved since baseline**: `{len(resolved_d)}`",
                "",
            ]
        )
        if new_d:
            lines.append("| Rule | Module | File | Message |")
            lines.append("|---|---|---|---|")
            for item in new_d[:50]:
                lines.append(
                    f"| `{item['rule']}` | `{item['module']}` | `{item['path']}` | {item['message']} |"
                )
            lines.append("")

    lines.append(
        "> See `docs/DEAD_CODE_AND_DEPENDENCIES.md` for handling false positives (`.vulture-whitelist.py`, "
        "`pyproject.toml [tool.deptry]`) or refreshing baselines (`python scripts/check_dead_code.py --update-baseline`)."
    )
    return "\n".join(lines) + "\n"


def run_checks(
    vulture_only: bool = False,
    deptry_only: bool = False,
    vulture_baseline_path: Path = DEFAULT_VULTURE_BASELINE,
    deptry_baseline_path: Path = DEFAULT_DEPTRY_BASELINE,
    update_baseline: bool = False,
    summary_file: Optional[str] = None,
    project_root: Path = PROJECT_ROOT,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> int:
    """Runs Vulture and/or Deptry checks against baselines and returns process exit code."""
    check_vulture = not deptry_only
    check_deptry = not vulture_only

    vulture_result = None
    deptry_result = None
    has_failure = False

    if check_vulture:
        v_findings, v_err = run_vulture(project_root=project_root, runner=runner)
        if v_err:
            print(f"[ERROR] {v_err}", file=sys.stderr)
            return 2
        if update_baseline:
            save_baseline_entries(
                vulture_baseline_path,
                "Known legacy dead-code findings baselined at adoption (#1144). New findings fail CI.",
                [
                    {
                        "path": item["path"],
                        "kind": item["kind"],
                        "symbol": item["symbol"],
                        "line": item["line"],
                    }
                    for item in v_findings
                ],
                sort_key=vulture_finding_key,
            )
        v_baseline = load_baseline_entries(vulture_baseline_path)
        new_v, matched_v, resolved_v = filter_new_findings(v_findings, v_baseline, vulture_finding_key)
        vulture_result = (v_findings, new_v, matched_v, resolved_v)
        if new_v:
            has_failure = True

    if check_deptry:
        d_findings, d_err = run_deptry(project_root=project_root, runner=runner)
        if d_err:
            print(f"[ERROR] {d_err}", file=sys.stderr)
            return 2
        if update_baseline:
            save_baseline_entries(
                deptry_baseline_path,
                "Known deptry dependency findings baselined at adoption (#1144). New findings fail CI.",
                [
                    {
                        "rule": item["rule"],
                        "module": item["module"],
                        "path": item["path"],
                        "reason": item["message"] or "Baselined legacy dependency finding.",
                    }
                    for item in d_findings
                ],
                sort_key=deptry_finding_key,
            )
        d_baseline = load_baseline_entries(deptry_baseline_path)
        new_d, matched_d, resolved_d = filter_new_findings(d_findings, d_baseline, deptry_finding_key)
        deptry_result = (d_findings, new_d, matched_d, resolved_d)
        if new_d:
            has_failure = True

    summary_text = format_step_summary(vulture_result, deptry_result)
    print(summary_text)

    target_summary = summary_file or os.environ.get("GITHUB_STEP_SUMMARY")
    if target_summary:
        try:
            with open(target_summary, "a", encoding="utf-8") as fh:
                fh.write("\n" + summary_text)
        except OSError as exc:
            print(f"[WARN] Could not write summary to {target_summary}: {exc}", file=sys.stderr)

    return 1 if has_failure else 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint for dead-code and dependency audit checks."""
    parser = argparse.ArgumentParser(description="Run Vulture & Deptry baseline checks (#1144).")
    parser.add_argument("--vulture-only", action="store_true", help="Only run Vulture dead code scan.")
    parser.add_argument("--deptry-only", action="store_true", help="Only run Deptry dependency scan.")
    parser.add_argument(
        "--vulture-baseline",
        type=Path,
        default=DEFAULT_VULTURE_BASELINE,
        help="Path to Vulture JSON baseline file.",
    )
    parser.add_argument(
        "--deptry-baseline",
        type=Path,
        default=DEFAULT_DEPTRY_BASELINE,
        help="Path to Deptry JSON baseline file.",
    )
    parser.add_argument(
        "--update-baseline",
        action="store_true",
        help="Regenerate baseline JSON files from current Vulture and Deptry output.",
    )
    parser.add_argument("--summary-file", default=None, help="Optional Markdown summary output file.")
    args = parser.parse_args(argv)
    return run_checks(
        vulture_only=args.vulture_only,
        deptry_only=args.deptry_only,
        vulture_baseline_path=args.vulture_baseline,
        deptry_baseline_path=args.deptry_baseline,
        update_baseline=args.update_baseline,
        summary_file=args.summary_file,
    )


if __name__ == "__main__":
    sys.exit(main())
