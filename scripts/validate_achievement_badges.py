"""
CLI script to validate data/achievement_badges.json against
data/schemas/achievement_badges.schema.json in CI and local checks (#1222).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.achievement_badge_service import (  # noqa: E402
    DEFAULT_BADGES_PATH,
    DEFAULT_BADGES_SCHEMA_PATH,
    validate_badge_definitions_file,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate preparation achievement badge rules JSON file."
    )
    parser.add_argument(
        "--data",
        default=DEFAULT_BADGES_PATH,
        help="Path to the achievement badges JSON file.",
    )
    parser.add_argument(
        "--schema",
        default=DEFAULT_BADGES_SCHEMA_PATH,
        help="Path to the achievement badges JSON schema file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as validation errors.",
    )
    args = parser.parse_args()

    result = validate_badge_definitions_file(
        data_path=args.data,
        schema_path=args.schema,
    )

    print(f"Validated achievement badges bank: {result['badge_count']} badges.")
    for warning in result["warnings"]:
        print(f"[WARNING] {warning}")
    for error in result["errors"]:
        print(f"[ERROR] {error}")

    if result["errors"] or (args.strict and result["warnings"]):
        print("Achievement badge rules validation FAILED.")
        return 1

    print("Achievement badge rules validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
