"""
Simple Startup Benchmark Script
===============================
Measures fresh-process import time of the core document/resume modules
and verifies whether heavy libraries (PyPDF2, docx, reportlab) are loaded
eagerly at import time.

Usage:
    python scripts/benchmark_startup.py [--runs 3]
"""

import argparse
import statistics
import subprocess
import sys
import time

BENCHMARK_SNIPPET = """
import sys, time, types
if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        s = types.ModuleType("dotenv")
        s.load_dotenv = lambda *a, **kw: False
        sys.modules["dotenv"] = s

t0 = time.perf_counter()
import utils.pdf_reader
import utils.resume_builder
import utils.report_generator
import utils.resume_exporter
import utils.resume_generator
import utils.format_checker
import utils.pdf_accessibility
import utils.pdf_page_issue_detector
elapsed_ms = (time.perf_counter() - t0) * 1000.0
loaded = [m for m in ("PyPDF2", "docx", "reportlab") if m in sys.modules]
print(f"{elapsed_ms:.2f}|{','.join(loaded)}")
"""


def run_once() -> tuple[float, list[str]]:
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark startup import time.")
    parser.add_argument("--runs", type=int, default=3, help="Number of fresh-process runs.")
    args = parser.parse_args()

    timings = []
    eager_libs = []
    for _ in range(max(1, args.runs)):
        ms, loaded = run_once()
        timings.append(ms)
        eager_libs = loaded

    median_ms = statistics.median(timings)
    print(f"Runs ({len(timings)}): {[round(t, 2) for t in timings]} ms")
    print(f"Median import time: {median_ms:.2f} ms")
    print(f"Eager heavy libraries in sys.modules at startup: {eager_libs or 'none'}")


if __name__ == "__main__":
    main()
