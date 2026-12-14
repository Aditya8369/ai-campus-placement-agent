import json
import os
from typing import Any, Dict, Optional


class FollowupComposerError(Exception):
    """Raised when post-interview follow-up email inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_followup_templates(templates_path: Optional[str] = None) -> Dict[str, Any]:
    path = templates_path or os.path.join("data", "followup_email_templates.json")
    if not os.path.exists(path):
        raise FollowupComposerError(
            f"Follow-up email templates dataset not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def compose_followup_email(
    payload: Dict[str, Any],
    templates_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Composes a tone-calibrated post-interview email across:
      - `thank_you_24h`: 24-hour post-interview thank-you email
      - `recruiter_checkin_7d`: 7-day polite recruiter status check-in
      - `deadline_extension_request`: Polite offer deadline extension request
      - `final_round_value_add`: Post-final-round architecture/proof-of-work follow-up
    """
    if not isinstance(payload, dict):
        raise FollowupComposerError("Invalid follow-up email payload.")

    dataset = load_followup_templates(templates_path)
    scenarios: Dict[str, Dict[str, Any]] = dataset.get("scenarios", {})
    tones: Dict[str, Dict[str, Any]] = dataset.get("tones", {})

    scenario_id = str(payload.get("scenario") or "thank_you_24h").strip().lower()
    if scenario_id not in scenarios:
        raise FollowupComposerError(
            f"Unsupported follow-up scenario '{scenario_id}'. "
            f"Valid options: {', '.join(scenarios.keys())}."
        )

    tone_id = str(payload.get("tone") or "warm_professional").strip().lower()
    if tone_id not in tones:
        tone_id = "warm_professional"

    student_name = str(payload.get("student_name") or "").strip()
    if not student_name:
        raise FollowupComposerError("Your name (`student_name`) is required.")

    company = str(payload.get("company") or "").strip()
    if not company:
        raise FollowupComposerError("Company name is required.")

    role = str(payload.get("role") or "").strip()
    if not role:
        raise FollowupComposerError("Target role is required.")

    recipient_full = str(payload.get("recipient_name") or "").strip()
    recipient_first_name = (
        recipient_full.split()[0] if recipient_full else "Hiring Team"
    )

    conversation_highlight = str(
        payload.get("conversation_highlight")
        or "scaling backend APIs and system reliability"
    ).strip()
    candidate_strength = str(
        payload.get("candidate_strength")
        or "building full-stack Python and React applications with automated testing"
    ).strip()
    round_stage = str(payload.get("round_stage") or "final technical interview").strip()
    portfolio_or_phone = str(
        payload.get("portfolio_or_phone") or "https://github.com/your-handle"
    ).strip()
    requested_deadline_date = str(
        payload.get("requested_deadline_date") or "next Friday"
    ).strip()

    try:
        days_elapsed = int(payload.get("days_elapsed") or 7)
    except (TypeError, ValueError):
        days_elapsed = 7
    days_elapsed = max(1, min(60, days_elapsed))

    sc_cfg = scenarios[scenario_id]
    tone_cfg = tones[tone_id]

    tokens = {
        "opening_salutation": tone_cfg["opening_salutation"].format(
            recipient_first_name=recipient_first_name
        ),
        "signoff": tone_cfg["signoff"],
        "recipient_first_name": recipient_first_name,
        "student_name": student_name,
        "company": company,
        "role": role,
        "conversation_highlight": conversation_highlight,
        "candidate_strength": candidate_strength,
        "round_stage": round_stage,
        "portfolio_or_phone": portfolio_or_phone,
        "requested_deadline_date": requested_deadline_date,
        "days_elapsed": days_elapsed,
    }

    subject = sc_cfg["subject_template"].format(**tokens).strip()
    body = sc_cfg["body_template"].format(**tokens).strip()

    word_count = len([w for w in body.split() if w])
    read_seconds = max(15, round((word_count / 200.0) * 60))

    return {
        "scenario": scenario_id,
        "scenario_label": sc_cfg["label"],
        "tone": tone_id,
        "tone_label": tone_cfg["label"],
        "recommended_window": sc_cfg.get("recommended_window", ""),
        "subject": subject,
        "body": body,
        "telemetry": {
            "word_count": word_count,
            "char_count": len(body),
            "estimated_read_seconds": read_seconds,
        },
        "tips": sc_cfg.get("tips", []),
    }
