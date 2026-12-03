"""
CLI script to validate data/skill_verification_quizzes.json against
data/schemas/skill_verification_quizzes.schema.json in CI and local checks.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.skill_quiz_service import (  # noqa: E402
    DEFAULT_QUIZ_BANK_PATH,
    DEFAULT_QUIZ_SCHEMA_PATH,
    validate_quiz_bank_file,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate skill verification quiz question bank data."
    )
    parser.add_argument(
        "--data",
        default=DEFAULT_QUIZ_BANK_PATH,
        help="Path to the skill verification quiz bank JSON file.",
    )
    parser.add_argument(
        "--schema",
        default=DEFAULT_QUIZ_SCHEMA_PATH,
        help="Path to the quiz bank JSON schema file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as validation errors.",
    )
    args = parser.parse_args()

    result = validate_quiz_bank_file(
        data_path=args.data,
        schema_path=args.schema,
    )

    print(
        f"Validated quiz bank: {result['skill_count']} skills, "
        f"{result['question_count']} questions."
    )
    for warning in result["warnings"]:
        print(f"[WARNING] {warning}")
    for error in result["errors"]:
        print(f"[ERROR] {error}")

    if result["errors"] or (args.strict and result["warnings"]):
        print("Skill verification quiz bank validation FAILED.")
        return 1

    print("Skill verification quiz bank validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
