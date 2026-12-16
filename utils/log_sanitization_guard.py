"""Sanitization helpers to prevent resume text and PII from appearing in logs.

Redacts email addresses, phone numbers, and candidate-provided resume text
from exception messages and diagnostic log payloads while preserving safe
error context (error type, stage, request_id, and text length).
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, Optional


EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_REGEX = re.compile(r"(?:\+?\d[\d\s().-]{7,}\d)")

SENSITIVE_FIELD_NAMES = frozenset(
    {
        "resume",
        "resume_text",
        "raw_text",
        "extracted_text",
        "cv_text",
        "candidate_text",
        "email",
        "phone",
        "address",
        "body",
    }
)


def redact_pii_from_text(text: str) -> str:
    """Redact email addresses and phone numbers from a diagnostic string."""
    if not text:
        return ""
    redacted = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)
    redacted = PHONE_REGEX.sub("[REDACTED_PHONE]", redacted)
    return redacted


def sanitize_exception_for_log(
    exc: BaseException,
    stage: str = "resume_processing",
    request_id: Optional[str] = None,
    resume_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a safe, PII-free diagnostic dictionary for server error logs."""
    raw_msg = str(exc)
    safe_msg = redact_pii_from_text(raw_msg)
    if resume_text and len(resume_text.strip()) >= 12:
        snippet = resume_text.strip()[:40]
        if snippet in safe_msg:
            safe_msg = "[REDACTED_RESUME_CONTEXT]"

    if len(safe_msg) > 200:
        safe_msg = safe_msg[:197] + "..."

    return {
        "stage": stage,
        "request_id": request_id or "unknown",
        "error_type": type(exc).__name__,
        "error_message": safe_msg,
        "resume_char_count": len(resume_text or ""),
    }


def sanitize_log_payload(
    payload: Dict[str, Any],
    extra_sensitive_keys: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    """Redact sensitive resume/PII fields from a structured log dictionary."""
    sensitive = set(SENSITIVE_FIELD_NAMES)
    if extra_sensitive_keys:
        sensitive.update(k.lower() for k in extra_sensitive_keys)

    cleaned: Dict[str, Any] = {}
    for key, value in (payload or {}).items():
        if str(key).lower() in sensitive:
            length = len(str(value)) if value is not None else 0
            cleaned[key] = f"[REDACTED len={length}]"
        elif isinstance(value, str):
            cleaned[key] = redact_pii_from_text(value)
        elif isinstance(value, dict):
            cleaned[key] = sanitize_log_payload(value, extra_sensitive_keys=extra_sensitive_keys)
        else:
            cleaned[key] = value
    return cleaned
