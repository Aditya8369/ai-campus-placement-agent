"""Validation for company-guide review dates.

Accepts documented ISO date formats (YYYY-MM-DD), rejects malformed or
impossible calendar dates with actionable error details, and marks missing
dates as 'unknown' rather than fabricating a date.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional


ISO_DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class ReviewDateValidationResult:
    """Result of validating a company-guide review date."""

    is_valid: bool
    status: str  # "valid", "unknown", "invalid"
    normalized_date: Optional[str] = None
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize validation result to a dictionary."""
        return {
            "is_valid": self.is_valid,
            "status": self.status,
            "normalized_date": self.normalized_date,
            "error_message": self.error_message,
        }


def validate_company_review_date(
    raw_date: Optional[str],
    entry_ref: str = "company_guide",
) -> ReviewDateValidationResult:
    """Validate a company-guide review_date against YYYY-MM-DD."""
    if raw_date is None or not str(raw_date).strip():
        return ReviewDateValidationResult(
            is_valid=True,
            status="unknown",
            normalized_date=None,
            error_message="",
        )

    cleaned = str(raw_date).strip()
    if not ISO_DATE_REGEX.match(cleaned):
        return ReviewDateValidationResult(
            is_valid=False,
            status="invalid",
            normalized_date=None,
            error_message=(
                f"Invalid review_date '{cleaned}' in {entry_ref}: "
                "expected YYYY-MM-DD format."
            ),
        )

    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError:
        return ReviewDateValidationResult(
            is_valid=False,
            status="invalid",
            normalized_date=None,
            error_message=(
                f"Impossible calendar date '{cleaned}' in {entry_ref}."
            ),
        )

    if parsed > date.today():
        return ReviewDateValidationResult(
            is_valid=False,
            status="invalid",
            normalized_date=None,
            error_message=(
                f"Review date '{cleaned}' in {entry_ref} cannot be in the future."
            ),
        )

    return ReviewDateValidationResult(
        is_valid=True,
        status="valid",
        normalized_date=parsed.isoformat(),
        error_message="",
    )
