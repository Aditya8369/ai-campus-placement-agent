from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

DRIVE_TYPES: Tuple[str, ...] = (
    "Full-Time Placement (FTE)",
    "Summer / Winter Internship",
    "Internship + PPO",
    "Pool Campus Drive",
    "Hackathon Hiring Challenge",
)


class DriveNoticeError(Exception):
    """Raised when campus placement drive notice inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_bullet_lines(raw_text: Any, fallback: List[str]) -> List[str]:
    if isinstance(raw_text, list):
        items = [str(x).strip() for x in raw_text if str(x).strip()]
    else:
        items = [
            ln.lstrip("-•*0123456789.) ").strip()
            for ln in str(raw_text or "").splitlines()
            if ln.strip()
        ]
    return items[:12] if items else list(fallback)


def generate_multi_channel_drive_notices(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Formats a campus recruitment drive announcement across three channels:
      1. WhatsApp / Telegram Broadcast (`*bold*` syntax, scannable bullets, link & deadline)
      2. Formal Institutional Email Notice (Subject line + structured body + T&P sign-off)
      3. GitHub Flavored Markdown (`.md`) archive bundle
    """
    if not isinstance(payload, dict):
        raise DriveNoticeError("Invalid drive notice payload.")

    company_name = str(payload.get("company_name") or "").strip()
    if not company_name:
        raise DriveNoticeError("Company name is required.")

    role_title = str(payload.get("role_title") or "").strip()
    if not role_title:
        raise DriveNoticeError("Role title is required (e.g., 'Software Engineer — SDE-1').")

    drive_type = str(payload.get("drive_type") or "Full-Time Placement (FTE)").strip()
    if drive_type not in DRIVE_TYPES:
        drive_type = "Full-Time Placement (FTE)"

    ctc_or_stipend = str(payload.get("ctc_or_stipend") or "As per company standards").strip()
    job_location = str(payload.get("job_location") or "Pune / Bengaluru / Hybrid").strip()
    drive_mode = str(payload.get("drive_mode") or "Online OA + On-Campus Interviews").strip()
    registration_deadline = str(payload.get("registration_deadline") or "").strip()
    if not registration_deadline:
        raise DriveNoticeError(
            "Registration deadline is required (e.g., 'December 12, 2026, 5:00 PM IST')."
        )

    registration_link = str(
        payload.get("registration_link") or "https://campus-placement.example.edu/apply"
    ).strip()

    company_brief = str(
        payload.get("company_brief")
        or f"{company_name} is hiring graduating engineering talent for its core product and platform engineering teams."
    ).strip()

    eligibility_items = _parse_bullet_lines(
        payload.get("eligibility_criteria"),
        fallback=[
            "Branches: B.E./B.Tech (CSE, IT, AI&DS, ECE)",
            "Academic Cutoff: Minimum 7.0 CGPA | >= 65% in 10th & 12th/Diploma",
            "Active Backlogs: Zero (0) active backlogs at the time of application",
        ],
    )

    selection_rounds = _parse_bullet_lines(
        payload.get("selection_rounds"),
        fallback=[
            "Round 1: Online Coding & Core CS Assessment (90 mins)",
            "Round 2: Technical Problem-Solving & Project Deep-Dive",
            "Round 3: Hiring Manager & HR Discussion",
        ],
    )

    coordinator_name = str(
        payload.get("coordinator_name") or "Training & Placement Cell"
    ).strip()
    institution_name = str(
        payload.get("institution_name") or "Department of Training & Placement"
    ).strip()

    # 1. WhatsApp / Telegram Broadcast Format
    wa_lines: List[str] = [
        f"*CAMPUS RECRUITMENT DRIVE: {company_name.upper()}*",
        f"*{role_title}* ({drive_type})",
        "",
        f"*Compensation:* {ctc_or_stipend}",
        f"*Location / Mode:* {job_location} | {drive_mode}",
        "",
        "*Eligibility Criteria:*",
    ]
    for el in eligibility_items:
        wa_lines.append(f"• {el}")

    wa_lines.extend(["", "*Selection Process:*"])
    for idx, rnd in enumerate(selection_rounds, start=1):
        wa_lines.append(f"{idx}. {rnd}")

    wa_lines.extend(
        [
            "",
            f"*Apply Here:* {registration_link}",
            f"*Registration Deadline:* {registration_deadline}",
            "",
            "_Note: Ensure your updated single-page PDF resume is uploaded before submitting. Late entries will not be entertained._",
            f"— *{coordinator_name}*",
        ]
    )
    whatsapp_telegram_text = "\n".join(wa_lines)

    # 2. Formal Email Notice (Subject + Body)
    email_subject = (
        f"[Campus Placement Notice] {company_name} — {role_title} ({drive_type}) | Apply by {registration_deadline}"
    )

    email_lines: List[str] = [
        "Dear Final-Year Students,",
        "",
        f"Greetings from the {institution_name}.",
        "",
        f"We are pleased to announce an upcoming campus recruitment drive by {company_name} for the role of {role_title} ({drive_type}).",
        "",
        "1. About the Organization & Role",
        f"   {company_brief}",
        "",
        "2. Drive Summary",
        f"   - Organization: {company_name}",
        f"   - Designation: {role_title}",
        f"   - Engagement Type: {drive_type}",
        f"   - Compensation / Stipend: {ctc_or_stipend}",
        f"   - Work Location: {job_location}",
        f"   - Assessment / Interview Mode: {drive_mode}",
        "",
        "3. Eligibility Criteria",
    ]
    for el in eligibility_items:
        email_lines.append(f"   - {el}")

    email_lines.extend(["", "4. Selection Workflow"])
    for idx, rnd in enumerate(selection_rounds, start=1):
        email_lines.append(f"   {idx}. {rnd}")

    email_lines.extend(
        [
            "",
            "5. Registration Instructions & Deadline",
            f"   - Registration Portal Link: {registration_link}",
            f"   - Strict Deadline: {registration_deadline}",
            "   - Mandatory Check: Verify your CGPA, active backlog count, and resume PDF link before submitting.",
            "",
            "Best wishes,",
            coordinator_name,
            institution_name,
        ]
    )
    formal_email_body = "\n".join(email_lines)

    # 3. GitHub Flavored Markdown Bundle
    md_lines: List[str] = [
        f"# Campus Drive Notice: {company_name} — {role_title}",
        "",
        f"- **Engagement Type:** {drive_type}",
        f"- **Compensation / Stipend:** {ctc_or_stipend}",
        f"- **Location & Mode:** {job_location} ({drive_mode})",
        f"- **Registration Link:** {registration_link}",
        f"- **Registration Deadline:** **{registration_deadline}**",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Eligibility Criteria",
        "",
    ]
    for el in eligibility_items:
        md_lines.append(f"- {el}")

    md_lines.extend(["", "## Selection Rounds", ""])
    for idx, rnd in enumerate(selection_rounds, start=1):
        md_lines.append(f"{idx}. {rnd}")

    md_lines.extend(
        [
            "",
            "---",
            "",
            "## WhatsApp / Telegram Broadcast Copy",
            "",
            "```text",
            whatsapp_telegram_text,
            "```",
            "",
            "## Formal Email Notice Copy",
            "",
            f"**Subject:** `{email_subject}`",
            "",
            "```text",
            formal_email_body,
            "```",
            "",
        ]
    )
    markdown_export = "\n".join(md_lines)

    return {
        "company_name": company_name,
        "role_title": role_title,
        "drive_type": drive_type,
        "registration_deadline": registration_deadline,
        "whatsapp_telegram_message": whatsapp_telegram_text,
        "formal_email_subject": email_subject,
        "formal_email_body": formal_email_body,
        "markdown_export": markdown_export,
        "telemetry": {
            "whatsapp_chars": len(whatsapp_telegram_text),
            "email_words": len([w for w in formal_email_body.split() if w]),
        },
    }
