import json
import os
from typing import Any, Dict, Optional

LINKEDIN_CONNECTION_HARD_LIMIT = 300


class OutreachWriterError(Exception):
    """Raised when outreach generator inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_outreach_templates(templates_path: Optional[str] = None) -> Dict[str, Any]:
    path = templates_path or os.path.join("data", "outreach_templates.json")
    if not os.path.exists(path):
        raise OutreachWriterError(
            f"Outreach templates dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _truncate_clean(text: str, max_len: int) -> str:
    cleaned = " ".join((text or "").split()).strip()
    if len(cleaned) <= max_len:
        return cleaned
    if max_len <= 3:
        return cleaned[:max_len]
    cut = cleaned[: max_len - 1].rsplit(" ", 1)[0].strip()
    return (cut if cut else cleaned[: max_len - 1]).rstrip(".,;:") + "…"


def compose_outreach_message(
    payload: Dict[str, Any],
    templates_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Composes a character-budgeted outreach message across supported channels:
      - `linkedin_connection`: Strictly enforces `<= 300` characters, automatically
        condensing long proof-of-work or college strings if needed so the message
        never exceeds LinkedIn's hard invite cap.
      - `referral_email`: Full structured referral request email with subject line.
      - `five_day_followup`: Polite 5-day follow-up email/DM with subject line.
      - `hiring_manager_cold`: Direct proof-of-work note for recruiters/managers.
    """
    if not isinstance(payload, dict):
        raise OutreachWriterError("Invalid outreach generator payload.")

    dataset = load_outreach_templates(templates_path)
    channels: Dict[str, Dict[str, Any]] = dataset.get("channels", {})

    channel_id = str(payload.get("channel") or "linkedin_connection").strip().lower()
    if channel_id not in channels:
        raise OutreachWriterError(
            f"Unsupported outreach channel '{channel_id}'. "
            f"Valid options: {', '.join(channels.keys())}."
        )

    channel_cfg = channels[channel_id]

    student_name = str(payload.get("student_name") or "").strip()
    if not student_name:
        raise OutreachWriterError("Your name (`student_name`) is required.")

    company = str(payload.get("company") or "").strip()
    if not company:
        raise OutreachWriterError("Target company name is required.")

    role = str(payload.get("role") or "").strip()
    if not role:
        raise OutreachWriterError("Target role is required.")

    recipient_full = str(payload.get("recipient_name") or "").strip()
    recipient_first_name = (
        recipient_full.split()[0] if recipient_full else "there"
    )

    college_or_bg = str(
        payload.get("college_or_background") or "final-year CS undergrad"
    ).strip()
    job_id = str(payload.get("job_id") or "").strip()
    proof_of_work = str(
        payload.get("proof_of_work")
        or "full-stack Python & React systems with automated testing"
    ).strip()
    resume_link = str(
        payload.get("resume_portfolio_link") or "https://github.com/your-handle"
    ).strip()

    try:
        days_since = int(payload.get("days_since_outreach") or 5)
    except (TypeError, ValueError):
        days_since = 5
    days_since = max(1, min(60, days_since))

    job_id_paren = f" ({job_id})" if job_id else ""
    job_id_bracket = f" [{job_id}]" if job_id else ""
    job_id_phrase = f" (Job ID: {job_id})" if job_id else ""

    max_chars = int(channel_cfg.get("max_chars", 1200))

    if channel_id == "linkedin_connection":
        # Progressive condensation guarantees <= 300 chars without mid-word clipping
        college_short = _truncate_clean(college_or_bg, 32)
        proof_budget = 85
        body = ""
        for attempt_budget in (85, 60, 40, 24):
            proof_short = _truncate_clean(proof_of_work, attempt_budget)
            candidate = channel_cfg["body_template"].format(
                recipient_first_name=recipient_first_name,
                student_name=student_name,
                college_short=college_short,
                role=_truncate_clean(role, 36),
                job_id_paren=_truncate_clean(job_id_paren, 20),
                company=_truncate_clean(company, 28),
                proof_short=proof_short,
            )
            body = " ".join(candidate.split()).strip()
            if len(body) <= LINKEDIN_CONNECTION_HARD_LIMIT:
                break
        if len(body) > LINKEDIN_CONNECTION_HARD_LIMIT:
            body = _truncate_clean(body, LINKEDIN_CONNECTION_HARD_LIMIT)
        subject = ""
    else:
        proof_short = _truncate_clean(proof_of_work, 90)
        tokens = {
            "recipient_first_name": recipient_first_name,
            "student_name": student_name,
            "college_or_background": college_or_bg,
            "role": role,
            "job_id_paren": job_id_paren,
            "job_id_bracket": job_id_bracket,
            "job_id_phrase": job_id_phrase,
            "company": company,
            "proof_of_work": proof_of_work,
            "proof_short": proof_short,
            "resume_portfolio_link": resume_link,
            "days_since_outreach": days_since,
        }
        subject = (
            channel_cfg.get("subject_template", "").format(**tokens).strip()
            if channel_cfg.get("has_subject")
            else ""
        )
        body = channel_cfg["body_template"].format(**tokens).strip()

    char_count = len(body)
    word_count = len([w for w in body.split() if w])
    remaining_chars = max_chars - char_count

    return {
        "channel": channel_id,
        "channel_label": channel_cfg["label"],
        "has_subject": bool(channel_cfg.get("has_subject")),
        "subject": subject,
        "body": body,
        "telemetry": {
            "char_count": char_count,
            "max_chars": max_chars,
            "remaining_chars": remaining_chars,
            "within_budget": char_count <= max_chars,
            "word_count": word_count,
        },
        "tips": channel_cfg.get("tips", []),
    }
