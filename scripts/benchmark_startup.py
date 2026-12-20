"""
Simple Startup Benchmark Script (#2319)
=======================================
Measures fresh-process import time of the core document, PDF, DOCX, AI,
HTML/link, and agent startup modules, checks whether heavy third-party
libraries are loaded eagerly at import time, and fails (exit code 1) if the
median import time exceeds the documented startup budget.

Usage:
    python scripts/benchmark_startup.py [--runs 3] [--budget-ms 250.0] [--json]
"""

import argparse
import json
import statistics
import subprocess
import sys
from typing import List, Tuple

DEFAULT_STARTUP_IMPORT_BUDGET_MS = 250.0

HEAVY_LIBRARIES: Tuple[str, ...] = (
    "google",
    "google.genai",
    "PyPDF2",
    "pypdf",
    "docx",
    "reportlab",
    "bs4",
    "requests",
    "urllib3",
)

STARTUP_MODULES: Tuple[str, ...] = (
    "utils.gemini",
    "utils.pdf_reader",
    "utils.pdf_metadata_service",
    "utils.pdf_link_inspector",
    "utils.resume_builder",
    "utils.report_generator",
    "utils.resume_exporter",
    "utils.resume_generator",
    "utils.format_checker",
    "utils.pdf_accessibility",
    "utils.pdf_page_issue_detector",
    "utils.job_url_extractor",
    "utils.resume_link_service",
    "utils.accessibility_audit",
    "utils.lighthouse_ci",
    "agents.outreach_agent",
    "agents.github_agent",
    "agents.coordinator",
)

_IMPORTS_BLOCK = "\n".join(f"import {mod}" for mod in STARTUP_MODULES)
_HEAVY_CHECK_TUPLE = repr(HEAVY_LIBRARIES)

BENCHMARK_SNIPPET = f"""
import sys, time, types
if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        s = types.ModuleType("dotenv")
        s.load_dotenv = lambda *a, **kw: False
        sys.modules["dotenv"] = s

t0 = time.perf_counter()
{_IMPORTS_BLOCK}
elapsed_ms = (time.perf_counter() - t0) * 1000.0
loaded = [m for m in {_HEAVY_CHECK_TUPLE} if m in sys.modules]
print(f"{{elapsed_ms:.2f}}|{{','.join(loaded)}}")
"""


def run_once() -> Tuple[float, List[str]]:
    proc = subprocess.run(
        [sys.executable, "-c", BENCHMARK_SNIPPET],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"Exit code {proc.returncode}")
    line = proc.stdout.strip().splitlines()[-1]
    ms_str, loaded_str = line.split("|", 1)
    loaded = [x for x in loaded_str.split(",") if x]
    return float(ms_str), loaded


def run_benchmark(runs: int = 3, budget_ms: float = DEFAULT_STARTUP_IMPORT_BUDGET_MS) -> dict:
    timings: List[float] = []
    eager_libs_union: List[str] = []
    for _ in range(max(1, runs)):
        ms, loaded = run_once()
        timings.append(round(ms, 2))
        for lib in loaded:
            if lib not in eager_libs_union:
                eager_libs_union.append(lib)

    median_ms = round(statistics.median(timings), 2)
    within_budget = median_ms <= float(budget_ms)
    passed = within_budget and not eager_libs_union
    return {
        "modules_count": len(STARTUP_MODULES),
        "runs_ms": timings,
        "median_ms": median_ms,
        "budget_ms": float(budget_ms),
        "within_budget": within_budget,
        "eager_heavy_libraries": eager_libs_union,
        "passed": passed,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark startup import time.")
    parser.add_argument("--runs", type=int, default=3, help="Number of fresh-process runs.")
    parser.add_argument(
        "--budget-ms",
        type=float,
        default=DEFAULT_STARTUP_IMPORT_BUDGET_MS,
        help=f"Maximum allowed median import time in ms (default: {DEFAULT_STARTUP_IMPORT_BUDGET_MS}).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit structured JSON benchmark output.",
    )
    args = parser.parse_args(argv)

    result = run_benchmark(runs=args.runs, budget_ms=args.budget_ms)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        print(f"Modules measured ({result['modules_count']}): {', '.join(STARTUP_MODULES)}")
        print(f"Runs ({len(result['runs_ms'])}): {result['runs_ms']} ms")
        print(f"Median import time: {result['median_ms']:.2f} ms")
        print(f"Startup import budget: {result['budget_ms']:.2f} ms ({status})")
        print(
            "Eager heavy libraries in sys.modules at startup: "
            f"{result['eager_heavy_libraries'] or 'none'}"
        )

    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
