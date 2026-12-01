"""
Opt-In AI Model & Prompt Regression Evaluation Runner (#981)
===========================================================
Never executes live model calls unless explicitly opted in via `--run-live`
or `RUN_AI_EVAL=true` with a dedicated API key (`AI_EVAL_GEMINI_API_KEY`).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.ai_eval_harness import (  # noqa: E402
    DEFAULT_DATASET_PATH,
    load_eval_dataset,
    run_evaluation,
    validate_dataset_no_real_pii,
)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Opt-in AI regression evaluation against real Gemini model (#981)."
    )
    parser.add_argument(
        "--dataset",
        default=str(DEFAULT_DATASET_PATH),
        help="Path to the fictional evaluation dataset JSON file.",
    )
    parser.add_argument(
        "--run-live",
        action="store_true",
        default=os.getenv("RUN_AI_EVAL", "").strip().lower() in ("1", "true", "yes"),
        help="Explicit opt-in flag required to call the live Gemini API.",
    )
    parser.add_argument(
        "--validate-dataset-only",
        action="store_true",
        help="Validate dataset schema and zero-PII hygiene without calling the model.",
    )
    parser.add_argument(
        "--api-key-env",
        default="AI_EVAL_GEMINI_API_KEY",
        help="Environment variable holding the dedicated evaluation Gemini API key.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional Gemini model override (defaults to AI_EVAL_MODEL / GEMINI_MODEL).",
    )
    parser.add_argument(
        "--min-pass-rate",
        type=float,
        default=1.0,
        help="Minimum aggregate property pass rate in [0.0, 1.0] required to exit 0.",
    )
    parser.add_argument(
        "--summary-file",
        default=os.getenv("GITHUB_STEP_SUMMARY", "").strip() or None,
        help="Optional Markdown summary output file path (defaults to GITHUB_STEP_SUMMARY).",
    )
    parser.add_argument(
        "--json-report",
        default=None,
        help="Optional path to write full machine-readable JSON evaluation report.",
    )
    parser.add_argument(
        "--system-prompt-file",
        default=None,
        help="Optional path to a custom system prompt file (useful for prompt testing).",
    )
    parser.add_argument(
        "--user-prompt-file",
        default=None,
        help="Optional path to a custom user prompt template file.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    dataset = load_eval_dataset(args.dataset)
    pii_issues = validate_dataset_no_real_pii(dataset)
    if pii_issues:
        print(f"[ERROR] Evaluation dataset contains disallowed data: {'; '.join(pii_issues)}", file=sys.stderr)
        return 1

    if args.validate_dataset_only:
        print(f"[OK] Validated {len(dataset['samples'])} fictional zero-PII evaluation samples.")
        return 0

    if not args.run_live:
        print(
            "[SKIPPED] Live AI evaluation is opt-in to protect API quota. "
            "Pass --run-live (or set RUN_AI_EVAL=true) with a dedicated API key to execute."
        )
        return 0

    api_key = os.getenv(args.api_key_env, "").strip()
    if not api_key:
        print(
            f"[SKIPPED] Environment variable '{args.api_key_env}' is not set. "
            "Provide a dedicated evaluation key to run live AI regression checks."
        )
        return 0

    sys_override = Path(args.system_prompt_file).read_text(encoding="utf-8") if args.system_prompt_file else None
    usr_override = Path(args.user_prompt_file).read_text(encoding="utf-8") if args.user_prompt_file else None

    report = run_evaluation(
        dataset_path=args.dataset,
        api_key=api_key,
        model_name=args.model,
        system_instruction=sys_override,
        user_prompt_template=usr_override,
        min_pass_rate=args.min_pass_rate,
        summary_file=args.summary_file,
    )

    print(report["markdown_summary"])
    if args.json_report:
        Path(args.json_report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_report).write_text(json.dumps(report, indent=2), encoding="utf-8")

    return 0 if report["overall_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
