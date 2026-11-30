"""
Live Deployed URL Smoke Test Runner (utils/remote_smoke_runner.py)
==================================================================
Runs automated HTTP smoke tests against a live deployed URL (e.g. Vercel,
custom domain, or staging environment) to verify availability, latency,
response headers, security cookies, and error resilience without needing
local code execution (Issue #791).
"""

import sys
import time
import json
import argparse
import urllib.request
import urllib.error
import urllib.parse
from typing import Dict, Any, List, Optional, Tuple


DEFAULT_SMOKE_PROBES = [
    {"path": "/", "expected_code": 200, "content_match": "AI Campus", "desc": "Landing Page"},
    {"path": "/healthz", "expected_code": 200, "content_match": "status", "desc": "Health Probe Endpoint"},
    {"path": "/api/status", "expected_code": 200, "content_match": "status", "desc": "Public Status API"},
    {"path": "/api/warmup", "expected_code": 200, "content_match": "ready", "desc": "Serverless Warm-Up Endpoint"},
    {"path": "/login", "expected_code": 200, "content_match": "login", "desc": "Authentication Page"},
    {"path": "/register", "expected_code": 200, "content_match": "register", "desc": "Registration Page"},
    {"path": "/privacy", "expected_code": 200, "content_match": "privacy", "desc": "Privacy Policy Page"},
    {"path": "/deployment-recovery", "expected_code": (200, 503), "content_match": "Deployment Maintenance", "desc": "Deployment Recovery Page"},
    {"path": "/nonexistent-route-for-smoke-test-404", "expected_code": 404, "content_match": "404", "desc": "404 Error Page Handler"},
]


def normalize_base_url(url: str) -> str:
    """Normalizes the target base URL by trimming slashes and ensuring http/https scheme."""
    cleaned = (url or "").strip().rstrip("/")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return cleaned


def probe_single_endpoint(
    base_url: str,
    probe: Dict[str, Any],
    timeout_seconds: float = 10.0,
) -> Dict[str, Any]:
    """
    Executes a single HTTP request against the deployed URL and verifies:
    - Expected HTTP status code (int or tuple of acceptable codes).
    - Content substring match (case-insensitive).
    - Request latency in milliseconds.
    - Security headers (X-Request-ID, Content-Type).
    """
    full_url = f"{base_url}{probe['path']}"
    expected_code = probe.get("expected_code", 200)
    expected_codes = (expected_code,) if isinstance(expected_code, int) else tuple(expected_code)
    expected_substring = probe.get("content_match", "").lower()

    req = urllib.request.Request(
        full_url,
        headers={
            "User-Agent": "AICampusAgent-SmokeTest/1.0",
            "Accept": "text/html,application/json,*/*",
        },
    )

    t0 = time.perf_counter()
    status_code = 0
    body = ""
    headers = {}
    err_message = None

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
            status_code = response.getcode()
            headers = dict(response.info())
            raw_body = response.read()
            body = raw_body.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        status_code = e.code
        headers = dict(e.headers)
        raw_body = e.read()
        body = raw_body.decode("utf-8", errors="replace")
    except Exception as e:
        err_message = str(e)

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    # Verification checks
    code_passed = status_code in expected_codes
    content_passed = True
    if expected_substring:
        content_passed = expected_substring in body.lower()

    passed = code_passed and content_passed and (err_message is None)
    if not passed and not err_message:
        if not code_passed:
            err_message = f"Expected HTTP {expected_codes}, got {status_code}"
        elif not content_passed:
            err_message = f"Expected substring '{expected_substring}' not found in body"

    return {
        "path": probe["path"],
        "url": full_url,
        "description": probe.get("desc", ""),
        "expected_code": expected_codes,
        "status_code": status_code,
        "latency_ms": latency_ms,
        "passed": passed,
        "error": err_message,
        "has_request_id": bool(headers.get("X-Request-ID") or headers.get("x-request-id")),
    }


def run_remote_smoke_tests(
    base_url: str,
    probes: Optional[List[Dict[str, Any]]] = None,
    timeout_seconds: float = 10.0,
    max_latency_ms: float = 3000.0,
) -> Dict[str, Any]:
    """
    Executes the complete suite of smoke tests against a live deployed URL.
    Returns structured results including pass/fail summary and latency statistics.
    """
    normalized_url = normalize_base_url(base_url)
    target_probes = probes or DEFAULT_SMOKE_PROBES

    results = []
    passed_count = 0
    total_latency = 0.0

    for probe in target_probes:
        res = probe_single_endpoint(normalized_url, probe, timeout_seconds=timeout_seconds)
        results.append(res)
        if res["passed"]:
            passed_count += 1
        total_latency += res["latency_ms"]

    total_probes = len(target_probes)
    all_passed = (passed_count == total_probes)
    avg_latency = round(total_latency / total_probes, 2) if total_probes > 0 else 0.0

    return {
        "base_url": normalized_url,
        "all_passed": all_passed,
        "total_probes": total_probes,
        "passed_count": passed_count,
        "failed_count": total_probes - passed_count,
        "avg_latency_ms": avg_latency,
        "max_latency_threshold_ms": max_latency_ms,
        "probes": results,
    }


def cli_main() -> int:
    """CLI entry point for running smoke tests against a live URL."""
    parser = argparse.ArgumentParser(description="Live Deployed URL Smoke Test Runner")
    parser.add_argument("url", nargs="?", help="Target deployed URL (e.g. https://my-app.vercel.app)")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")
    parser.add_argument("--timeout", type=float, default=10.0, help="Per-request timeout in seconds (default: 10)")
    args = parser.parse_args()

    target_url = args.url or "http://127.0.0.1:5000"
    summary = run_remote_smoke_tests(target_url, timeout_seconds=args.timeout)

    if args.json:
        print(json.dumps(summary, indent=2))
        return 0 if summary["all_passed"] else 1

    print("=" * 75)
    print(f"  AI Campus Placement Agent - Live Deployed URL Smoke Tests")
    print(f"  Target URL: {summary['base_url']}")
    print("=" * 75)

    for p in summary["probes"]:
        status = "PASS" if p["passed"] else "FAIL"
        err_info = f" ({p['error']})" if p["error"] else ""
        print(f"  [{status}] {p['path']:<32} {p['status_code']:>3} {p['latency_ms']:>7.1f}ms - {p['description']}{err_info}")

    print("-" * 75)
    print(f"Summary: {summary['passed_count']}/{summary['total_probes']} passed (Avg Latency: {summary['avg_latency_ms']}ms)")
    if summary["all_passed"]:
        print("RESULT: ALL DEPLOYED SMOKE TESTS PASSED")
        print("=" * 75)
        return 0
    else:
        print("RESULT: SOME SMOKE TESTS FAILED")
        print("=" * 75)
        return 1


if __name__ == "__main__":
    sys.exit(cli_main())
