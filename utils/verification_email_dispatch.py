"""Registration verification email dispatch and resend-guidance helpers.

Ensures registration verification emails are queued/sent with clear delivery
status, supports safe cooldown-throttled resends, and surfaces actionable
troubleshooting guidance if SMTP delivery fails or is unconfigured.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional


DEFAULT_RESEND_COOLDOWN_SECONDS = 60


@dataclass(frozen=True)
class VerificationEmailResult:
    """Outcome of dispatching or resending a registration verification email."""

    sent: bool
    recipient_masked: str
    status: str  # "sent", "cooldown_active", "smtp_unconfigured", "delivery_failed"
    retry_after_seconds: int
    user_message: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize result for API JSON responses."""
        return {
            "sent": self.sent,
            "recipient_masked": self.recipient_masked,
            "status": self.status,
            "retry_after_seconds": self.retry_after_seconds,
            "user_message": self.user_message,
        }


def mask_email_address(email: str) -> str:
    """Mask an email address for safe UI display (e.g. a***@example.com)."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if len(local) <= 1:
        return f"*@{domain}"
    return f"{local[0]}***@{domain}"


def dispatch_verification_email(
    recipient_email: str,
    verification_token: str,
    sender_fn: Optional[Callable[[str, str], bool]] = None,
    last_sent_at: Optional[float] = None,
    cooldown_seconds: int = DEFAULT_RESEND_COOLDOWN_SECONDS,
    now: Optional[float] = None,
) -> VerificationEmailResult:
    """Send a registration verification email with cooldown and failure handling."""
    masked = mask_email_address(recipient_email)
    current_time = float(now if now is not None else time.time())

    if last_sent_at is not None:
        elapsed = current_time - float(last_sent_at)
        if elapsed < cooldown_seconds:
            wait = max(1, int(cooldown_seconds - elapsed))
            return VerificationEmailResult(
                sent=False,
                recipient_masked=masked,
                status="cooldown_active",
                retry_after_seconds=wait,
                user_message=f"Please wait {wait}s before requesting another verification email.",
            )

    if sender_fn is None:
        return VerificationEmailResult(
            sent=False,
            recipient_masked=masked,
            status="smtp_unconfigured",
            retry_after_seconds=0,
            user_message=(
                "Email delivery is not configured in this environment. "
                "Contact the administrator or check your spam folder if SMTP is enabled."
            ),
        )

    try:
        ok = bool(sender_fn(recipient_email, verification_token))
    except Exception:
        ok = False

    if ok:
        return VerificationEmailResult(
            sent=True,
            recipient_masked=masked,
            status="sent",
            retry_after_seconds=cooldown_seconds,
            user_message=(
                f"Verification email sent to {masked}. "
                "Check your inbox and spam folder, or resend after 60 seconds."
            ),
        )

    return VerificationEmailResult(
        sent=False,
        recipient_masked=masked,
        status="delivery_failed",
        retry_after_seconds=10,
        user_message=(
            f"We could not deliver the verification email to {masked}. "
            "Please verify your email address and try resending shortly."
        ),
    )
