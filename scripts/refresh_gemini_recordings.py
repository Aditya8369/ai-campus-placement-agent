"""
Verify or Refresh Recorded Gemini API Contract Fixtures (#2002).

- In CI (`--verify-only`, default): Validates all recorded response fixtures
  (`success`, `blocked`, `rate_limited`, `truncated`), enforces zero PII/secrets,
  and verifies the client layer against every recording with zero network calls.
- Outside CI (`--refresh`): Refreshes live recordings using a real GEMINI_API_KEY
  and automatically strips personal data and credentials before writing to disk.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.gemini_recordings import (  # noqa: E402
    RECORDINGS_DIR,
    record_live_gemini_responses,
    verify_all_recorded_contracts,
)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify or refresh sanitized Gemini API contract recordings (#2002)."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--verify-only",
        action="store_true",
        default=True,
        help="Offline mode (CI default): validate contracts and replay client tests.",
    )
    mode.add_argument(
        "--refresh",
        action="store_true",
        help="Live mode (outside CI only): refresh recordings using a real GEMINI_API_KEY.",
    )
    parser.add_argument(
        "--api-key-env",
        default="GEMINI_API_KEY",
        help="Environment variable holding a real Gemini API key for --refresh.",
    )
    parser.add_argument(
        "--model",
        default=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        help="Gemini model name used when refreshing recordings.",
    )
    parser.add_argument(
        "--recordings-dir",
        default=str(RECORDINGS_DIR),
        help="Directory holding Gemini recording JSON files.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    if args.refresh:
        if os.getenv("CI", "").strip().lower() in ("1", "true", "yes"):
            print(
                "[ERROR] --refresh is disallowed in CI. Run outside CI with a real GEMINI_API_KEY.",
                file=sys.stderr,
            )
            return 1
        api_key = os.getenv(args.api_key_env, "").strip()
        if not api_key:
            print(
                f"[ERROR] Environment variable {args.api_key_env!r} is not set for live recording refresh.",
                file=sys.stderr,
            )
            return 1
        written = record_live_gemini_responses(
            api_key=api_key,
            model=args.model,
            recordings_dir=args.recordings_dir,
        )
        print(f"[OK] Refreshed sanitized Gemini recordings: {', '.join(k for k in written)}")

    try:
        summary = verify_all_recorded_contracts(recordings_dir=args.recordings_dir)
    except Exception as exc:
        print(f"[ERROR] Gemini recording contract check failed: {exc}", file=sys.stderr)
        return 1

    print(
        "[OK] Verified offline Gemini contract recordings: "
        + json.dumps(list(summary["scenarios"].keys()))
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
