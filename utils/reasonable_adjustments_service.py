"""
Reasonable Adjustments Guide & Diagnosis-Free Request Draft Service (#2377)
==========================================================================
Loads the curated adjustments guide catalog and constructs polite, editable
request email drafts from selected practical needs without requiring or
storing any medical diagnosis or health information.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

_DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "reasonable_adjustments_guide.json"


def load_adjustments_guide() -> Dict[str, Any]:
    """Load the static reasonable adjustments catalog and disclosure principles."""
    with _DATA_FILE.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return {
        "guide_version": str(payload.get("guide_version", "1.0")),
        "last_reviewed": str(payload.get("last_reviewed", "")),
        "disclosure_principles": list(payload.get("disclosure_principles", [])),
        "common_adjustments": list(payload.get("common_adjustments", [])),
    }


def _clean_line(value: Optional[str], max_len: int = 160) -> str:
    if not value:
        return ""
    cleaned = " ".join(str(value).strip().split())
    return cleaned[:max_len]


def build_adjustment_email_draft(
    selected_ids: List[str],
    *,
    recipient_name: Optional[str] = None,
    company_name: Optional[str] = None,
    role_title: Optional[str] = None,
    interview_stage: Optional[str] = None,
    student_name: Optional[str] = None,
    practical_note: Optional[str] = None,
    guide_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compose a polite, diagnosis-free email draft for the selected adjustment IDs.

    Pure and stateless: never persists user selections, notes, or medical info.
    """
    catalog = guide_data if guide_data is not None else load_adjustments_guide()
    by_id = {item["id"]: item for item in catalog.get("common_adjustments", []) if item.get("id")}

    selected_items: List[Dict[str, Any]] = []
    seen = set()
    for raw_id in selected_ids or []:
        key = str(raw_id or "").strip()
        if key in by_id and key not in seen:
            seen.add(key)
            selected_items.append(by_id[key])

    recipient = _clean_line(recipient_name, 80) or "Recruiting Team"
    company = _clean_line(company_name, 100)
    role = _clean_line(role_title, 100)
    stage = _clean_line(interview_stage, 100) or "upcoming interview/assessment process"
    sender = _clean_line(student_name, 80) or "[Your Name]"
    note = _clean_line(practical_note, 260)

    context_parts = []
    if role:
        context_parts.append(role)
    if company:
        context_parts.append(company)
    role_company_phrase = " - ".join(context_parts)

    subject_context = role_company_phrase or "Interview Process"
    subject = f"Request for Interview Adjustment - {subject_context}"

    intro_target = f" for the {role} role" if role else ""
    if company:
        intro_target += f" at {company}"

    lines = [f"Dear {recipient},", ""]
    lines.append(
        f"Thank you for inviting me to participate in the {stage}{intro_target}. "
        "I am looking forward to speaking with your team."
    )
    lines.append("")

    if selected_items:
        lines.append(
            "To ensure I can participate smoothly and demonstrate my abilities fairly, "
            "I would like to kindly request the following practical adjustment(s):"
        )
        for item in selected_items:
            lines.append(f"- {item['title']}: {item['email_phrase']}")
    else:
        lines.append(
            "I am writing to inquire about requesting a practical format or access adjustment "
            "for the upcoming assessment so I can participate fairly."
        )

    if note:
        lines.extend(["", f"Additional logistical context: {note}"])

    lines.extend(
        [
            "",
            "Please let me know what works best for your process or if any advance scheduling "
            "details are needed from my side.",
            "",
            "Best regards,",
            sender,
        ]
    )

    return {
        "subject": subject,
        "body": "\n".join(lines),
        "selected_ids": [item["id"] for item in selected_items],
        "disclosure_required": False,
        "stored": False,
    }
