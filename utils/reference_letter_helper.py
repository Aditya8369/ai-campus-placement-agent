"""
Reference Letter Request Helper (#1951)
======================================
Generates polite, tailored reference-letter request email drafts for three
recipient types:
  - professor (Professor / Faculty Advisor)
  - internship_manager (Internship Manager / Supervisor)
  - project_guide (Project Guide / Capstone Mentor)

Includes an attachment/preparation checklist (resume, deadline, target role,
project highlights) and a clear deadline field so students can edit and copy
the complete draft in one action.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_FILE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "reference_letter_templates.json"
)


class ReferenceLetterError(Exception):
    """Raised when reference letter request inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_reference_letter_templates(
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load recipient templates and attachment checklist from JSON."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.exists():
        raise ReferenceLetterError(
            f"Reference letter templates file not found: {target}",
            status_code=500,
        )
    raw = json.loads(target.read_text(encoding="utf-8"))
    return copy.deepcopy(raw)


def compose_reference_letter_request(
    payload: Dict[str, Any],
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Generate a tailored reference letter request email for `professor`,
    `internship_manager`, or `project_guide` with explicit deadline and checklist.
    """
    if not isinstance(payload, dict):
        raise ReferenceLetterError("Invalid request payload.")

    dataset = load_reference_letter_templates(data_path=data_path)
    recipient_types: Dict[str, Dict[str, Any]] = dataset.get("recipient_types", {})
    checklist: List[Dict[str, Any]] = dataset.get("attachment_checklist", [])

    recipient_type = str(payload.get("recipient_type") or "professor").strip().lower()
    if recipient_type not in recipient_types:
        raise ReferenceLetterError(
            f"Unsupported recipient_type '{recipient_type}'. "
            f"Valid options: {', '.join(recipient_types.keys())}."
        )

    student_name = str(payload.get("student_name") or "").strip()
    if not student_name:
        raise ReferenceLetterError("Your name (`student_name`) is required.")

    target_role = str(payload.get("target_role") or "").strip()
    if not target_role:
        raise ReferenceLetterError("Target role or program (`target_role`) is required.")

    deadline = str(payload.get("deadline") or "").strip()
    if not deadline:
        raise ReferenceLetterError("A clear submission deadline (`deadline`) is required.")

    purpose = str(payload.get("purpose") or "job").strip().lower()
    if purpose not in ("job", "higher_studies"):
        purpose = "job"

    recipient_name = str(payload.get("recipient_name") or "").strip()
    context_detail = str(payload.get("context_detail") or "").strip()
    cfg = recipient_types[recipient_type]

    if not context_detail:
        if recipient_type == "professor":
            context_detail = "your course"
        elif recipient_type == "internship_manager":
            context_detail = "my internship on your team"
        else:
            context_detail = "our project"

    if recipient_name:
        salutation = cfg["default_salutation"].format(recipient_name=recipient_name)
    else:
        salutation = cfg["fallback_salutation"]

    relationship_line = cfg["relationship_sentence"].format(context_detail=context_detail)
    value_key = "value_sentence_higher_studies" if purpose == "higher_studies" else "value_sentence_job"
    value_line = cfg[value_key].format(target_role=target_role)

    subject_prefix = "Recommendation Request" if purpose == "higher_studies" else "Reference Request"
    subject = f"{subject_prefix}: {target_role} — {student_name} (Deadline: {deadline})"

    if purpose == "higher_studies":
        closing_purpose = f"applying for {target_role}"
    else:
        closing_purpose = f"applying for the {target_role} position"

    body = (
        f"{salutation}\n\n"
        f"I hope you are doing well.\n\n"
        f"I am currently {closing_purpose}, and I am writing to kindly ask if you would feel comfortable serving as a reference for me. "
        f"{relationship_line} {value_line}\n\n"
        f"Key Details:\n"
        f"- Target Role / Program: {target_role}\n"
        f"- Deadline: {deadline}\n\n"
        f"To make this as easy as possible, I have attached my updated resume, a short summary of our work together, and the submission instructions. "
        f"Please let me know if your schedule does not allow this—I completely understand.\n\n"
        f"Thank you very much for your time and support.\n\n"
        f"Warm regards,\n"
        f"{student_name}"
    )

    full_draft = f"Subject: {subject}\n\n{body}"

    return {
        "recipient_type": recipient_type,
        "recipient_label": cfg["label"],
        "purpose": purpose,
        "student_name": student_name,
        "recipient_name": recipient_name,
        "target_role": target_role,
        "deadline": deadline,
        "context_detail": context_detail,
        "subject": subject,
        "body": body,
        "full_draft": full_draft,
        "checklist": checklist,
    }
