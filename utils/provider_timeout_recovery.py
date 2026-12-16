"""Recoverable timeout handling for AI provider calls.

Ensures provider timeouts produce a clear, recoverable user message,
avoid saving duplicate partial results, and provide a safe retry path
bound to the same request_id.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class ProviderTimeoutResponse:
    """Structured recoverable response when an AI provider call times out."""

    timed_out: bool
    http_status: int
    error_code: str
    request_id: str
    should_save_result: bool
    can_retry: bool
    retry_after_seconds: int
    user_message: str
    recovery_steps: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize timeout response for API JSON output."""
        return {
            "timed_out": self.timed_out,
            "http_status": self.http_status,
            "error_code": self.error_code,
            "request_id": self.request_id,
            "should_save_result": self.should_save_result,
            "can_retry": self.can_retry,
            "retry_after_seconds": self.retry_after_seconds,
            "user_message": self.user_message,
            "recovery_steps": list(self.recovery_steps),
        }


def is_timeout_exception(exc: BaseException) -> bool:
    """Return True if the exception represents a provider or network timeout."""
    if isinstance(exc, TimeoutError):
        return True
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return "timeout" in name or "timed out" in msg or "gateway timeout" in msg


def build_timeout_recovery_response(
    request_id: str,
    timeout_seconds: Optional[int] = None,
    retry_after_seconds: int = 5,
) -> ProviderTimeoutResponse:
    """Build a recoverable timeout response that avoids duplicate saved results."""
    duration_hint = f" after {timeout_seconds}s" if timeout_seconds else ""
    return ProviderTimeoutResponse(
        timed_out=True,
        http_status=504,
        error_code="ai_provider_timeout",
        request_id=request_id,
        should_save_result=False,
        can_retry=True,
        retry_after_seconds=max(1, int(retry_after_seconds)),
        user_message=(
            f"The AI provider timed out{duration_hint} before completing the analysis. "
            "No duplicate result was saved."
        ),
        recovery_steps=[
            "Click 'Retry Analysis' to safely re-run using the same request ID.",
            "If timeouts persist, try shortening very long resume or job description text.",
        ],
    )
