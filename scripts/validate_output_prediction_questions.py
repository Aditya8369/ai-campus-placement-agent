"""
CLI script to validate data/output_prediction_questions.json against
data/schemas/output_prediction_questions.schema.json in CI and local checks (#1224).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.output_prediction_service import (  # noqa: E402
    DEFAULT_BANK_PATH,
    DEFAULT_SCHEMA_PATH,
    validate_output_prediction_bank_file,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate code-reading & output prediction question bank data."
    )
    parser.add_argument(
        "--data",
        default=DEFAULT_BANK_PATH,
        help="Path to the output prediction question bank JSON file.",
    )
    parser.add_argument(
        "--schema",
        default=DEFAULT_SCHEMA_PATH,
        help="Path to the output prediction JSON schema file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as validation errors.",
    )
    args = parser.parse_args()

    result = validate_output_prediction_bank_file(
        data_path=args.data,
        schema_path=args.schema,
    )

    print(
        f"Validated output prediction bank: {result['topic_count']} topics, "
        f"{result['question_count']} questions."
    )
    for warning in result["warnings"]:
        print(f"[WARNING] {warning}")
    for error in result["errors"]:
        print(f"[ERROR] {error}")

    if result["errors"] or (args.strict and result["warnings"]):
        print("Output prediction question bank validation FAILED.")
        return 1

    print("Output prediction question bank validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
