"""
Interview Invitation Reply Generator Service (#2217).

Generates polite, complete email replies for Accept, Reschedule, and Decline
scenarios from entered company, role, invited date/time, and alternative time
fields, ensures zero unfilled placeholder text remains, validates required
fields with structured field errors, and provides a pre-send confirmation
checklist (time zone, interview mode, required documents).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from utils.input_validator import HTML_TAGS_REGEX, ValidationError

VALID_REPLY_TYPES = ("accept", "reschedule", "decline")

REPLY_TYPE_META: Dict[str, Dict[str, str]] = {
    "accept": {
        "label": "Accept Invitation",
        "description": "Confirm attendance for the proposed interview date and time.",
    },
    "reschedule": {
        "label": "Request Reschedule",
        "description": "Politely propose an alternative time due to a class, exam, or schedule clash.",
    },
    "decline": {
        "label": "Politely Decline",
        "description": "Withdraw courteously and thank the team for considering your application.",
    },
}

CONFIRMATION_CHECKLIST: List[Dict[str, str]] = [
    {
        "id": "timezone",
        "label": "Time Zone",
        "detail": "Confirm the time zone (e.g., IST / UTC offset) for both the original slot and any suggested alternative.",
    },
    {
        "id": "mode",
        "label": "Interview Mode & Meeting Details",
        "detail": "Verify whether the round is virtual (meeting link/platform) or in-person (campus/office room address).",
    },
    {
        "id": "documents",
        "label": "Required Documents",
        "detail": "Confirm if an updated resume PDF, college ID, transcripts, or portfolio links should be attached or kept ready.",
    },
]

_PLACEHOLDER_PATTERNS = (
    re.compile(r"\[[^\]]+\]"),
    re.compile(r"\{\{[^}]+\}\}"),
    re.compile(r"\{[a-zA-Z_][a-zA-Z0-9_]*\}"),
    re.compile(r"<[a-zA-Z_][a-zA-Z0-9_\s]*>"),
    re.compile(r"\b(?:TBD|TODO|INSERT_[A-Z0-9_]+|PLACEHOLDER)\b", re.IGNORECASE),
)


def _clean_field(raw_val: Any, max_len: int = 160) -> str:
    if raw_val is None:
        return ""
    text = HTML_TAGS_REGEX.sub("", str(raw_val)).replace("<", "").replace(">", "")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def has_unfilled_placeholders(text: str) -> bool:
    """Returns True if any unfilled bracketed/templated placeholder pattern is found."""
    content = str(text or "")
    return any(pat.search(content) for pat in _PLACEHOLDER_PATTERNS)


def generate_interview_reply(
    *,
    reply_type: Any,
    company: Any,
    role: Any,
    date: Any,
    alternative_time: Any = "",
    candidate_name: Any = "",
    recruiter_name: Any = "",
    reason: Any = "",
    time_zone: Any = "",
) -> Dict[str, Any]:
    """
    Generates a polished interview invitation reply for `accept`, `reschedule`,
    or `decline` scenarios with structured validation errors on missing fields.
    """
    clean_type = str(reply_type or "").strip().lower()
    if clean_type not in VALID_REPLY_TYPES:
        raise ValidationError(
            "Please choose a valid reply type: accept, reschedule, or decline.",
            {"reply_type": "Choose accept, reschedule, or decline."},
        )

    clean_company = _clean_field(company, max_len=120)
    clean_role = _clean_field(role, max_len=120)
    clean_date = _clean_field(date, max_len=120)
    clean_alt = _clean_field(alternative_time, max_len=140)
    clean_candidate = _clean_field(candidate_name, max_len=100)
    clean_recruiter = _clean_field(recruiter_name, max_len=100)
    clean_reason = _clean_field(reason, max_len=240)
    clean_tz = _clean_field(time_zone, max_len=40)

    field_errors: Dict[str, str] = {}
    if not clean_company:
        field_errors["company"] = "Company name is required."
    if not clean_role:
        field_errors["role"] = "Role title is required."
    if not clean_date:
        field_errors["date"] = "Invited interview date/time is required."
    if clean_type == "reschedule" and not clean_alt:
        field_errors["alternative_time"] = (
            "Please provide an alternative date/time when requesting a reschedule."
        )

    if field_errors:
        raise ValidationError(
            "Please complete all required fields before generating a reply: "
            + ", ".join(field_errors.values()),
            field_errors,
        )

    tz_suffix = f" ({clean_tz})" if clean_tz and clean_tz.lower() not in clean_date.lower() else ""
    invited_slot = f"{clean_date}{tz_suffix}"
    alt_tz_suffix = f" ({clean_tz})" if clean_tz and clean_alt and clean_tz.lower() not in clean_alt.lower() else ""
    alt_slot = f"{clean_alt}{alt_tz_suffix}" if clean_alt else ""

    greeting = f"Dear {clean_recruiter}," if clean_recruiter else "Dear Hiring Team,"
    closing = (
        f"Best regards,\n{clean_candidate}"
        if clean_candidate
        else "Best regards,\nCandidate"
    )

    if clean_type == "accept":
        subject = f"Interview Confirmation: {clean_role} at {clean_company}"
        body = (
            f"{greeting}\n\n"
            f"Thank you for inviting me to interview for the {clean_role} position at {clean_company}. "
            f"I am pleased to confirm my availability for the scheduled slot on {invited_slot}.\n\n"
            f"Could you please confirm the meeting link or venue details and let me know if any "
            f"documents should be shared beforehand?\n\n"
            f"I look forward to speaking with the team.\n\n"
            f"{closing}"
        )
    elif clean_type == "reschedule":
        subject = f"Request to Reschedule Interview: {clean_role} at {clean_company}"
        reason_clause = (
            clean_reason.rstrip(".")
            if clean_reason
            else "an unavoidable academic exam conflict at that hour"
        )
        body = (
            f"{greeting}\n\n"
            f"Thank you very much for inviting me to interview for the {clean_role} position at {clean_company}. "
            f"Unfortunately, I am unable to attend on {invited_slot} due to {reason_clause}.\n\n"
            f"Would it be possible to reschedule the interview to {alt_slot}? "
            f"I remain enthusiastic about the opportunity and apologize for any inconvenience caused.\n\n"
            f"{closing}"
        )
    else:
        subject = f"Interview Invitation Update: {clean_role} at {clean_company}"
        note_clause = (
            f" ({clean_reason.rstrip('.')})" if clean_reason else ""
        )
        body = (
            f"{greeting}\n\n"
            f"Thank you sincerely for considering me and extending an interview invitation for the {clean_role} "
            f"position at {clean_company} on {invited_slot}.\n\n"
            f"After careful consideration{note_clause}, I must respectfully withdraw my candidacy and decline the "
            f"interview at this time so you can move forward promptly with other candidates.\n\n"
            f"I truly appreciate your time and wish the {clean_company} team every success.\n\n"
            f"{closing}"
        )

    if has_unfilled_placeholders(subject) or has_unfilled_placeholders(body):
        raise ValueError("Generated draft unexpectedly contains placeholder syntax.")

    full_text = f"Subject: {subject}\n\n{body}"
    return {
        "reply_type": clean_type,
        "reply_type_label": REPLY_TYPE_META[clean_type]["label"],
        "subject": subject,
        "body": body,
        "full_text": full_text,
        "char_count": len(body),
        "confirmation_checklist": CONFIRMATION_CHECKLIST,
        "has_unfilled_placeholders": False,
    }
