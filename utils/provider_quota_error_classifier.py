"""Provider quota and rate-limit error classification for analysis failures.

Distinguishes HTTP 429 / quota-exhaustion errors from invalid-input or
general server errors so users receive actionable recovery guidance and are
not prompted to immediately retry when quota is exhausted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


QUOTA_KEYWORDS: Tuple[str, ...] = (
    "quota",
    "rate limit",
    "rate_limit",
    "too many requests",
    "resource exhausted",
    "resource_exhausted",
    "insufficient_quota",
    "billing",
    "credit",
    "exceeded your current quota",
)

TRANSIENT_KEYWORDS: Tuple[str, ...] = (
    "timeout",
    "timed out",
    "temporarily unavailable",
    "service unavailable",
    "bad gateway",
    "gateway timeout",
    "connection reset",
    "connection aborted",
)

INPUT_ERROR_KEYWORDS: Tuple[str, ...] = (
    "invalid argument",
    "invalid_request_error",
    "context length",
    "token limit",
    "maximum context",
    "unsupported file",
    "empty resume",
    "malformed",
)

RETRY_AFTER_REGEX = re.compile(
    r"(?:retry\s+after|try\s+again\s+in)\s+(\d+)\s*(s|sec|seconds|m|min|minutes)?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AnalysisFailureClassification:
    """Structured classification of an AI analysis failure."""

    category: str  # "quota_exhausted", "rate_limited", "invalid_input", "transient_server", "general_error"
    http_status: int
    retry_recommended: bool
    retry_after_seconds: Optional[int]
    user_title: str
    user_message: str
    next_steps: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize classification for API error responses."""
        return {
            "category": self.category,
            "http_status": self.http_status,
            "retry_recommended": self.retry_recommended,
            "retry_after_seconds": self.retry_after_seconds,
            "user_title": self.user_title,
            "user_message": self.user_message,
            "next_steps": list(self.next_steps),
        }


def _extract_retry_after_seconds(
    error_text: str,
    explicit_retry_after: Optional[int] = None,
) -> Optional[int]:
    """Extract a retry-after delay in seconds from headers or error text."""
    if explicit_retry_after is not None and explicit_retry_after > 0:
        return int(explicit_retry_after)
    match = RETRY_AFTER_REGEX.search(error_text or "")
    if not match:
        return None
    value = int(match.group(1))
    unit = (match.group(2) or "s").lower()
    if unit.startswith("m"):
        return value * 60
    return value


def classify_analysis_error(
    error: Any,
    status_code: Optional[int] = None,
    retry_after_seconds: Optional[int] = None,
) -> AnalysisFailureClassification:
    """Classify an AI provider or pipeline error into an actionable user response."""
    raw_text = str(error or "").strip()
    lowered = raw_text.lower()
    delay = _extract_retry_after_seconds(raw_text, retry_after_seconds)

    is_quota = (
        "insufficient_quota" in lowered
        or "exceeded your current quota" in lowered
        or "billing" in lowered
        or ("quota" in lowered and "rate" not in lowered)
    )
    if is_quota:
        return AnalysisFailureClassification(
            category="quota_exhausted",
            http_status=429,
            retry_recommended=False,
            retry_after_seconds=delay,
            user_title="AI Provider Quota Exhausted",
            user_message=(
                "The AI provider quota has been reached. "
                "Immediate retries will continue to fail until quota resets or billing is updated."
            ),
            next_steps=[
                "Wait for the provider quota window to reset or switch to another configured AI provider.",
                "Contact the administrator if this quota limit persists.",
            ],
        )

    is_rate_limit = status_code == 429 or any(
        kw in lowered for kw in ("rate limit", "rate_limit", "too many requests", "resource exhausted", "resource_exhausted")
    )
    if is_rate_limit:
        wait_hint = f" Please wait about {delay} seconds before trying again." if delay else " Please wait a moment before trying again."
        return AnalysisFailureClassification(
            category="rate_limited",
            http_status=429,
            retry_recommended=False,
            retry_after_seconds=delay,
            user_title="Too Many Requests",
            user_message=f"The AI service is currently rate-limiting requests.{wait_hint}",
            next_steps=[
                "Do not click Analyze repeatedly; wait for the cooldown period to finish.",
                "Try again once the rate-limit window clears.",
            ],
        )

    is_input_error = status_code in (400, 422) or any(kw in lowered for kw in INPUT_ERROR_KEYWORDS)
    if is_input_error:
        return AnalysisFailureClassification(
            category="invalid_input",
            http_status=400,
            retry_recommended=False,
            retry_after_seconds=None,
            user_title="Input Needs Adjustment",
            user_message="The submitted resume or job description could not be processed as provided.",
            next_steps=[
                "Shorten very long text or upload a standard text-based PDF/DOCX.",
                "Verify that the resume is not empty before submitting again.",
            ],
        )

    is_transient = status_code in (502, 503, 504) or any(kw in lowered for kw in TRANSIENT_KEYWORDS)
    if is_transient:
        return AnalysisFailureClassification(
            category="transient_server",
            http_status=503,
            retry_recommended=True,
            retry_after_seconds=delay or 10,
            user_title="Temporary Service Issue",
            user_message="The analysis service experienced a temporary connection or timeout issue.",
            next_steps=[
                "Wait a few seconds and retry the analysis.",
            ],
        )

    return AnalysisFailureClassification(
        category="general_error",
        http_status=status_code or 500,
        retry_recommended=True,
        retry_after_seconds=None,
        user_title="Analysis Failed",
        user_message="An unexpected error occurred while running the analysis.",
        next_steps=[
            "Try running the analysis again.",
            "If the problem continues, check the application logs or contact support.",
        ],
    )


def format_error_response_payload(
    error: Any,
    status_code: Optional[int] = None,
    retry_after_seconds: Optional[int] = None,
) -> Tuple[Dict[str, Any], int]:
    """Return a (json_payload, http_status) tuple for Flask error handlers."""
    classified = classify_analysis_error(
        error=error,
        status_code=status_code,
        retry_after_seconds=retry_after_seconds,
    )
    return {"error": classified.to_dict()}, classified.http_status


def is_quota_or_rate_limit_error(
    error: Any,
    status_code: Optional[int] = None,
) -> bool:
    """Return True if the error represents provider quota exhaustion or rate limiting."""
    classified = classify_analysis_error(error=error, status_code=status_code)
    return classified.category in ("quota_exhausted", "rate_limited")


def get_retry_guidance_message(classification: AnalysisFailureClassification) -> str:
    """Return a concise UI-ready retry guidance string for an error classification."""
    if not classification.retry_recommended:
        if classification.retry_after_seconds:
            return f"Do not retry immediately. Wait {classification.retry_after_seconds}s before trying again."
        return "Do not retry immediately; resolve the quota or input issue first."
    if classification.retry_after_seconds:
        return f"Safe to retry after {classification.retry_after_seconds}s."
    return "Safe to retry now."
