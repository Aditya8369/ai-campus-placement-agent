#!/usr/bin/env python3
"""
External Resource Link Checker (#1799)
======================================
Reads external HTTP/HTTPS URLs from `data/*.json` files, checks them with
bounded retries, distinguishes confirmed non-200 responses from temporary
network errors, and formats Markdown broken-link reports for CI Job Summaries.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data"
DEFAULT_IGNORE_FILE = ROOT_DIR / ".link-check-ignore"

DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_RETRIES = 2
DEFAULT_BACKOFF_SECONDS = 0.5
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; AICampusLinkChecker/1.0)"

TRANSIENT_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})
HEAD_FALLBACK_STATUSES = frozenset({403, 405, 501})
SKIP_METADATA_KEYS = frozenset({"$schema", "$id"})


def load_ignore_patterns(ignore_file: Optional[Path] = None, extra_ignores: Optional[Sequence[str]] = None) -> List[str]:
    """Loads URL ignore patterns from `.link-check-ignore` and CLI overrides."""
    patterns: List[str] = []
    if ignore_file and Path(ignore_file).exists():
        for raw_line in Path(ignore_file).read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            patterns.append(line)
    for extra in extra_ignores or ():
        clean = str(extra or "").strip()
        if clean:
            patterns.append(clean)
    return patterns


def is_url_ignored(url: str, ignore_patterns: Sequence[str]) -> bool:
    """Returns True if `url` matches an exact entry or glob pattern in `ignore_patterns`."""
    for pat in ignore_patterns:
        if url == pat or fnmatch.fnmatch(url, pat):
            return True
    return False


def _walk_json_urls(node: Any, source_file: str, found: Dict[str, List[str]], key_name: str = "") -> None:
    """Recursively extracts HTTP/HTTPS URLs from parsed JSON while skipping schema metadata."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in SKIP_METADATA_KEYS:
                continue
            _walk_json_urls(v, source_file, found, key_name=k)
    elif isinstance(node, list):
        for item in node:
            _walk_json_urls(item, source_file, found, key_name=key_name)
    elif isinstance(node, str):
        val = node.strip()
        if val.startswith(("http://", "https://")) and key_name not in SKIP_METADATA_KEYS:
            sources = found.setdefault(val, [])
            if source_file not in sources:
                sources.append(source_file)


def extract_resource_urls(
    data_dir: Path = DEFAULT_DATA_DIR,
    files: Optional[Sequence[Path]] = None,
) -> Dict[str, List[str]]:
    """
    Collects unique external URLs mapped to sorted source filenames from data JSON files.
    Skips schema definitions under `data/schemas/`.
    """
    url_sources: Dict[str, List[str]] = {}
    targets: List[Path] = []
    if files:
        targets = [Path(f) for f in files if Path(f).exists()]
    elif Path(data_dir).exists():
        targets = sorted(
            p for p in Path(data_dir).rglob("*.json")
            if p.is_file() and "schemas" not in p.parts
        )

    for json_path in targets:
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        try:
            rel_name = str(json_path.resolve().relative_to(ROOT_DIR.resolve()))
        except ValueError:
            rel_name = str(json_path)
        _walk_json_urls(payload, rel_name, url_sources)

    return dict(sorted(url_sources.items()))


def _request_status(
    url: str,
    timeout: float,
    opener: Callable[..., Any],
) -> Tuple[Optional[int], str, bool]:
    """
    Performs HEAD (falling back to GET on 403/405/501) and returns
    `(http_status, detail, is_temporary_error)`.
    """
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(
            url,
            method=method,
            headers={"User-Agent": DEFAULT_USER_AGENT},
        )
        try:
            with opener(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None)
                if status is None:
                    status = resp.getcode()
                status_int = int(status)
                if status_int == 200:
                    return 200, "OK", False
                if method == "HEAD" and status_int in HEAD_FALLBACK_STATUSES:
                    continue
                is_temp = status_int in TRANSIENT_HTTP_STATUSES
                return status_int, f"HTTP {status_int}", is_temp
        except urllib.error.HTTPError as err:
            code = int(err.code)
            reason = err.reason
            try:
                err.close()
            except Exception:
                pass
            if method == "HEAD" and code in HEAD_FALLBACK_STATUSES:
                continue
            is_temp = code in TRANSIENT_HTTP_STATUSES
            return code, f"HTTP {code} ({reason})", is_temp
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            return None, f"Network error: {getattr(err, 'reason', err)}", True

    return None, "Unexpected request failure", True


def check_single_url(
    url: str,
    sources: Sequence[str],
    retries: int = DEFAULT_RETRIES,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    opener: Callable[..., Any] = urllib.request.urlopen,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """Checks a URL with bounded retries on non-200 responses and transient errors."""
    attempts = max(1, int(retries) + 1)
    last_status: Optional[int] = None
    last_detail = ""
    last_temp = False

    for attempt in range(attempts):
        status, detail, is_temp = _request_status(url, timeout=timeout, opener=opener)
        last_status = status
        last_detail = detail
        last_temp = is_temp
        if status == 200:
            return {
                "url": url,
                "sources": list(sources),
                "status_code": 200,
                "ok": True,
                "temporary_error": False,
                "attempts": attempt + 1,
                "detail": "OK",
            }
        if attempt < attempts - 1 and backoff_seconds > 0:
            sleep_fn(backoff_seconds * (2 ** attempt))

    return {
        "url": url,
        "sources": list(sources),
        "status_code": last_status,
        "ok": False,
        "temporary_error": last_temp,
        "attempts": attempts,
        "detail": last_detail,
    }


def check_resource_links(
    data_dir: Path = DEFAULT_DATA_DIR,
    files: Optional[Sequence[Path]] = None,
    ignore_file: Optional[Path] = DEFAULT_IGNORE_FILE,
    extra_ignores: Optional[Sequence[str]] = None,
    retries: int = DEFAULT_RETRIES,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    opener: Callable[..., Any] = urllib.request.urlopen,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """Reads resource URLs from data files, filters ignores, and checks reachability."""
    url_map = extract_resource_urls(data_dir=data_dir, files=files)
    ignore_patterns = load_ignore_patterns(ignore_file=ignore_file, extra_ignores=extra_ignores)

    ignored_urls: List[Dict[str, Any]] = []
    healthy_urls: List[Dict[str, Any]] = []
    broken_links: List[Dict[str, Any]] = []
    network_errors: List[Dict[str, Any]] = []

    for url, sources in url_map.items():
        if is_url_ignored(url, ignore_patterns):
            ignored_urls.append({"url": url, "sources": sources})
            continue
        res = check_single_url(
            url,
            sources=sources,
            retries=retries,
            timeout=timeout,
            backoff_seconds=backoff_seconds,
            opener=opener,
            sleep_fn=sleep_fn,
        )
        if res["ok"]:
            healthy_urls.append(res)
        elif res["temporary_error"]:
            network_errors.append(res)
        else:
            broken_links.append(res)

    return {
        "total_urls": len(url_map),
        "checked_count": len(healthy_urls) + len(broken_links) + len(network_errors),
        "ignored_count": len(ignored_urls),
        "healthy_count": len(healthy_urls),
        "broken_count": len(broken_links),
        "network_error_count": len(network_errors),
        "ignored_urls": ignored_urls,
        "healthy_urls": healthy_urls,
        "broken_links": broken_links,
        "network_errors": network_errors,
    }


def format_markdown_summary(report: Dict[str, Any]) -> str:
    """Formats broken links and temporary network errors as a GitHub Job Summary table."""
    lines = [
        "## External Resource Link Check Summary",
        "",
        f"- **Total URLs discovered**: {report['total_urls']}",
        f"- **Checked**: {report['checked_count']} (Ignored: {report['ignored_count']})",
        f"- **HTTP 200 OK**: {report['healthy_count']}",
        f"- **Broken Links (Non-200)**: {report['broken_count']}",
        f"- **Temporary Network Errors**: {report['network_error_count']}",
        "",
    ]

    if report["broken_links"]:
        lines.extend([
            "### Broken Links",
            "| URL | Status / Detail | Source File(s) |",
            "| --- | --- | --- |",
        ])
        for item in report["broken_links"]:
            sources_str = ", ".join(item["sources"])
            lines.append(f"| {item['url']} | {item['detail']} | `{sources_str}` |")
        lines.append("")

    if report["network_errors"]:
        lines.extend([
            "### Temporary Network Errors (Non-Fatal)",
            "| URL | Detail | Source File(s) |",
            "| --- | --- | --- |",
        ])
        for item in report["network_errors"]:
            sources_str = ", ".join(item["sources"])
            lines.append(f"| {item['url']} | {item['detail']} | `{sources_str}` |")
        lines.append("")

    if not report["broken_links"] and not report["network_errors"]:
        lines.append("All checked resource links returned HTTP 200 OK.")
        lines.append("")

    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check external resource URLs in data/*.json for non-200 responses with retries."
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="Path to data directory.")
    parser.add_argument("--files", nargs="*", type=Path, default=None, help="Specific JSON files to check.")
    parser.add_argument("--ignore-file", type=Path, default=DEFAULT_IGNORE_FILE, help="Ignore pattern file path.")
    parser.add_argument("--ignore-url", action="append", default=[], help="Additional URL or glob pattern to ignore.")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES, help="Retry attempts after first failure.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="Per-request timeout (seconds).")
    parser.add_argument("--json", action="store_true", default=False, help="Print JSON output.")
    parser.add_argument(
        "--strict",
        action="store_true",
        default=False,
        help="Also fail with exit code 1 on temporary network errors.",
    )
    parser.add_argument(
        "--warn-only",
        action="store_true",
        default=False,
        help="Always exit 0 after reporting findings in logs and job summary.",
    )
    args = parser.parse_args(argv)

    try:
        report = check_resource_links(
            data_dir=args.data_dir,
            files=args.files,
            ignore_file=args.ignore_file,
            extra_ignores=args.ignore_url,
            retries=args.retries,
            timeout=args.timeout,
        )
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        print(f"Error checking resource links: {exc}", file=sys.stderr)
        return 2

    summary_md = format_markdown_summary(report)
    summary_file = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as fh:
            fh.write(summary_md + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(summary_md)

    if args.warn_only:
        return 0
    if report["broken_count"] > 0:
        return 1
    if args.strict and report["network_error_count"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
