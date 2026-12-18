"""Input-quality check for job descriptions that are too short to match reliably.

Detects one-line or very brief job descriptions, explains why match results
may be incomplete, and lets the user continue only after acknowledging the
limitation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


MIN_RELIABLE_JD_WORDS = 25


@dataclass(frozen=True)
class JDLengthQualityReport:
    """Quality check result for a pasted job description."""

    is_too_short: bool
    word_count: int
    requires_acknowledgement: bool
    warning_message: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize quality report for UI or API response."""
        return {
            "is_too_short": self.is_too_short,
            "word_count": self.word_count,
            "requires_acknowledgement": self.requires_acknowledgement,
            "warning_message": self.warning_message,
        }


def check_jd_length_reliability(
    job_description: str,
    min_words: int = MIN_RELIABLE_JD_WORDS,
) -> JDLengthQualityReport:
    """Check whether a job description has enough detail for reliable matching."""
    words = (job_description or "").strip().split()
    count = len(words)
    if count < min_words:
        return JDLengthQualityReport(
            is_too_short=True,
            word_count=count,
            requires_acknowledgement=True,
            warning_message=(
                f"This job description only has {count} words, which may not include "
                "enough skills or requirements for a reliable match. Paste the full "
                "requirements section or confirm that you want to continue with incomplete results."
            ),
        )
    return JDLengthQualityReport(
        is_too_short=False,
        word_count=count,
        requires_acknowledgement=False,
        warning_message="",
    )
