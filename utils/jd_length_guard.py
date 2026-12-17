"""Job-description length-limit enforcement with explicit truncation notice.

Prevents pasted job descriptions from being silently cut off by reporting
the exact character limit, whether truncation occurred, and how many
characters were omitted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


DEFAULT_MAX_JD_CHARS = 8000


@dataclass(frozen=True)
class JDLengthGuardResult:
    """Result of checking a pasted job description against the character limit."""

    text: str
    original_length: int
    max_length: int
    was_truncated: bool
    omitted_chars: int
    notice_message: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize length guard result."""
        return {
            "text": self.text,
            "original_length": self.original_length,
            "max_length": self.max_length,
            "was_truncated": self.was_truncated,
            "omitted_chars": self.omitted_chars,
            "notice_message": self.notice_message,
        }


def enforce_jd_length_limit(
    job_description: str,
    max_length: int = DEFAULT_MAX_JD_CHARS,
) -> JDLengthGuardResult:
    """Enforce max_length on a job description and return an explicit notice if truncated."""
    raw = job_description or ""
    orig_len = len(raw)
    limit = max(100, int(max_length))

    if orig_len <= limit:
        return JDLengthGuardResult(
            text=raw,
            original_length=orig_len,
            max_length=limit,
            was_truncated=False,
            omitted_chars=0,
            notice_message="",
        )

    omitted = orig_len - limit
    return JDLengthGuardResult(
        text=raw[:limit],
        original_length=orig_len,
        max_length=limit,
        was_truncated=True,
        omitted_chars=omitted,
        notice_message=(
            f"Job description exceeded the {limit}-character limit; "
            f"{omitted} trailing characters were not included in the analysis."
        ),
    )
