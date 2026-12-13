"""Maintainer CLI script to inspect locally aggregated anonymous feature usage counts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.anonymous_usage_counters import (  # noqa: E402
    DEFAULT_COUNTERS_PATH,
    format_usage_report,
    get_aggregated_counts,
)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="View aggregated anonymous feature usage counters.")
    parser.add_argument("--path", default=str(DEFAULT_COUNTERS_PATH), help="Path to usage_counters.json")
    parser.add_argument("--json", action="store_true", help="Output raw JSON counts")
    args = parser.parse_args(argv)

    target = Path(args.path)
    if args.json:
        print(json.dumps(get_aggregated_counts(store_path=target), indent=2, sort_keys=True))
    else:
        print(format_usage_report(store_path=target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
