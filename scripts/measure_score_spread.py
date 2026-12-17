"""
CLI Script to Measure Repeated Resume Score Spread (#2003).

Runs the same sample resume + job description multiple times against either the
offline deterministic fake/mocked model (default) or the configured live provider
(`--mode real`) and compares the observed score spread against the documented
acceptance target (`config.ANALYSIS_MAX_SCORE_SPREAD`, default <= 3 points).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.score_stability import load_sample_resume, run_repeat_score_benchmark  # noqa: E402


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run repeated resume evaluations and report score spread (#2003)."
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Number of repeated runs on the sample resume (default: 5).",
    )
    parser.add_argument(
        "--mode",
        choices=("mock", "real"),
        default="mock",
        help="Execution mode: 'mock' (offline default) or 'real' (live LLM provider).",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Override generation temperature (defaults to config.AI_TEMPERATURE).",
    )
    parser.add_argument(
        "--top-p",
        type=float,
        default=None,
        help="Override generation top_p (defaults to config.AI_TOP_P).",
    )
    parser.add_argument(
        "--max-spread",
        type=float,
        default=None,
        help="Maximum acceptable spread in points (defaults to config.ANALYSIS_MAX_SCORE_SPREAD).",
    )
    parser.add_argument(
        "--resume-file",
        default=None,
        help="Optional path to a fictional sample resume text file.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional model identifier override.",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Optional output path to save the full JSON benchmark report.",
    )
    return parser.parse_args(argv)


def format_report(report: dict) -> str:
    cfg = report["generation_settings"]
    ats = report["metrics"]["ats_score"]
    match = report["metrics"]["match_percentage"]
    status = "PASS" if report["passed"] else "FAIL"

    lines = [
        f"Score Consistency Report (#2003) [{status}]",
        f"Mode: {report['mode']} | Runs: {report['runs']} | "
        f"temperature={cfg['temperature']} | top_p={cfg['top_p']} | "
        f"target_max_spread<={report['max_acceptable_spread']}",
        "-" * 72,
    ]
    for row in report["per_run"]:
        lines.append(
            f"  Run {row['run']}: ats_score={row['ats_score']:.1f}, match_percentage={row['match_percentage']:.1f}"
        )
    lines.extend(
        [
            "-" * 72,
            f"  ats_score        min={ats['min']:.1f} max={ats['max']:.1f} "
            f"spread={ats['spread']:.1f} mean={ats['mean']:.2f} stdev={ats['stdev']:.2f}",
            f"  match_percentage min={match['min']:.1f} max={match['max']:.1f} "
            f"spread={match['spread']:.1f} mean={match['mean']:.2f} stdev={match['stdev']:.2f}",
            f"  Max observed spread: {report['max_observed_spread']:.1f} "
            f"(target <= {report['max_acceptable_spread']:.1f}) -> {status}",
        ]
    )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    resume_text = load_sample_resume(args.resume_file) if args.resume_file else None
    try:
        report = run_repeat_score_benchmark(
            runs=args.runs,
            resume_text=resume_text,
            mode=args.mode,
            temperature=args.temperature,
            top_p=args.top_p,
            max_spread=args.max_spread,
            model=args.model,
        )
    except Exception as exc:
        print(f"[ERROR] Failed to execute score spread benchmark: {exc}", file=sys.stderr)
        return 1

    print(format_report(report))

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
