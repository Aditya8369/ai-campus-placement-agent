"""
LinkedIn & Email Outreach Message Generator for Alumni and Recruiters (#1220)
=============================================================================
Generates concise, polite cold outreach messages for:
- connection_request (LinkedIn Connection Note, hard 300-character limit)
- alumni_chat (Alumni Informational Chat)
- referral_request (Polite Referral Request — never asks for referral in line 1)
- recruiter_follow_up (Recruiter Follow-Up)

Messages are filled from the student's profile, target company, and one
personal detail. Nothing is sent automatically; only optional user-saved drafts
are persisted.
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

COLD_OUTREACH_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "connection_request": {
        "label": "LinkedIn Connection Note",
        "platform": "LinkedIn Connection",
        "max_chars": 300,
        "has_subject": False,
        "description": "Strict 300-character LinkedIn note referencing your personal detail without asking for a referral.",
    },
    "alumni_chat": {
        "label": "Alumni Informational Chat",
        "platform": "LinkedIn / Email",
        "max_chars": 700,
        "has_subject": True,
        "description": "Warm note to an alumnus asking for a brief 15-minute chat to learn about their team.",
    },
    "referral_request": {
        "label": "Referral Request",
        "platform": "LinkedIn / Email",
        "max_chars": 900,
        "has_subject": True,
        "description": "Value-first message opening with personal context before making a polite optional referral ask.",
    },
    "recruiter_follow_up": {
        "label": "Recruiter Follow-Up",
        "platform": "Email / LinkedIn",
        "max_chars": 800,
        "has_subject": True,
        "description": "Brief, courteous follow-up after an application, info session, or initial screen.",
    },
}

_FIRST_LINE_REFERRAL_RE = re.compile(r"\b(?:refer|referral|referring)\b", re.IGNORECASE)
_GREETING_RE = re.compile(r"^\s*(?:hi|hello|dear|good\s+(?:morning|afternoon|evening))\b", re.IGNORECASE)


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_outreach_drafts_table(conn: sqlite3.Connection) -> None:
    """Ensure `student_outreach_drafts` table and index exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_outreach_drafts (
            id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            template_key TEXT NOT NULL,
            target_company TEXT NOT NULL,
            target_role TEXT NOT NULL DEFAULT '',
            recipient_name TEXT NOT NULL DEFAULT '',
            personal_detail TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT '',
            message_body TEXT NOT NULL,
            max_chars INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_outreach_drafts_sid "
        "ON student_outreach_drafts(student_id, updated_at DESC)"
    )
    conn.commit()


def inspect_profile_completeness_for_outreach(profile: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify missing profile details needed to personalize outreach templates."""
    prof = profile if isinstance(profile, dict) else {}
    full_name = str(prof.get("full_name") or "").strip()
    college = str(prof.get("college") or "").strip()
    department = str(prof.get("department") or "").strip()
    skills = [str(s).strip() for s in (prof.get("skills") or []) if str(s).strip()]

    missing_labels: List[str] = []
    if not full_name:
        missing_labels.append("Full Name")
    if not college:
        missing_labels.append("College / Institution")
    if not department:
        missing_labels.append("Department / Major")
    if not skills:
        missing_labels.append("Technical Skills")

    prompt = ""
    if missing_labels:
        prompt = (
            f"Profile tip: Add {', '.join(missing_labels)} in your Profile so messages "
            "auto-fill with your background instead of placeholders."
        )

    return {
        "has_missing": bool(missing_labels),
        "missing_fields": missing_labels,
        "profile_prompt": prompt,
        "summary": {
            "full_name": full_name,
            "college": college,
            "department": department,
            "grad_year": prof.get("grad_year"),
            "skills": skills[:3],
        },
    }


def _collapse_spaces(text: str) -> str:
    return re.sub(r"[ \t]+", " ", (text or "").replace("\r\n", "\n")).strip()


def enforce_character_limit(
    text: str,
    max_chars: int,
    *,
    required_phrase: str = "",
) -> str:
    """
    Strictly trim `text` so `len(result) <= max_chars` cleanly at word boundaries
    while preserving `required_phrase` whenever mathematically possible.
    """
    cleaned = _collapse_spaces(text)
    if len(cleaned) <= max_chars:
        return cleaned

    phrase = _collapse_spaces(required_phrase)
    if phrase and phrase.lower() in cleaned.lower():
        # Preserve the clause containing required_phrase if possible
        if len(phrase) + 25 <= max_chars:
            prefix_budget = max_chars - len(phrase) - 4
            prefix = cleaned[:max(0, prefix_budget)].rsplit(" ", 1)[0].rstrip(" ,;:-")
            candidate = f"{prefix} ({phrase})." if prefix else phrase
            if len(candidate) <= max_chars:
                return candidate

    cutoff = max(1, max_chars - 3)
    trimmed = cleaned[:cutoff].rsplit(" ", 1)[0].rstrip(" ,;:-")
    if not trimmed:
        trimmed = cleaned[:cutoff]
    result = f"{trimmed}..."
    return result[:max_chars]


def evaluate_politeness_checklist(
    message_body: str,
    *,
    template_key: str,
    company: str,
    personal_detail: str,
    max_chars: int,
) -> List[Dict[str, Any]]:
    """Return concrete politeness and length checks for the generated message."""
    body = (message_body or "").strip()
    non_empty_lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    first_line = non_empty_lines[0] if non_empty_lines else ""
    # Also check first sentence in case opening paragraph holds greeting + line 1 ask
    first_sentence = re.split(r"(?<=[.!?])\s+", " ".join(non_empty_lines[:2]))[0] if non_empty_lines else ""

    no_first_line_referral = not (
        _FIRST_LINE_REFERRAL_RE.search(first_line)
        or _FIRST_LINE_REFERRAL_RE.search(first_sentence)
    )
    within_limit = 0 < len(body) <= max_chars

    detail_clean = _collapse_spaces(personal_detail).lower()
    detail_present = bool(detail_clean and detail_clean in body.lower())
    if not detail_present and detail_clean:
        # Check substantial token overlap if lightly rephrased
        tokens = [t for t in re.findall(r"[a-z0-9]{4,}", detail_clean)]
        if tokens:
            hits = sum(1 for t in tokens if t in body.lower())
            detail_present = hits >= max(1, (len(tokens) + 1) // 2)

    company_present = bool(company.strip() and company.strip().lower() in body.lower())
    polite_greeting = bool(_GREETING_RE.match(body))

    return [
        {
            "id": "within_limit",
            "label": f"Fits within {max_chars}-character limit ({len(body)}/{max_chars})",
            "passed": within_limit,
        },
        {
            "id": "no_first_line_referral",
            "label": "Does not ask for a referral in the first line",
            "passed": no_first_line_referral,
        },
        {
            "id": "includes_personal_detail",
            "label": "Includes your specific personal detail",
            "passed": detail_present,
        },
        {
            "id": "includes_company",
            "label": "Mentions the target company clearly",
            "passed": company_present,
        },
        {
            "id": "polite_greeting",
            "label": "Opens with a courteous greeting",
            "passed": polite_greeting,
        },
    ]


def _polish_with_ai(prompt: str, api_key: str) -> str:
    """Isolated Gemini call wrapper so tests can cleanly mock AI polishing."""
    import google.genai as genai  # type: ignore
    from utils.llm.gemini_provider import get_gemini_request_timeout, run_with_timeout

    timeout_sec = get_gemini_request_timeout()
    try:
        from google.genai import types  # type: ignore

        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_sec * 1000)),
        )
    except Exception:
        client = genai.Client(api_key=api_key)

    resp = run_with_timeout(
        lambda: client.models.generate_content(model="gemini-2.5-flash", contents=prompt),
        timeout_seconds=timeout_sec,
        operation_name="Cold Outreach Gemini polish",
    )
    return (getattr(resp, "text", "") or "").strip()


def _build_deterministic_message(
    *,
    template_key: str,
    profile_summary: Dict[str, Any],
    company: str,
    role: str,
    recipient_name: str,
    personal_detail: str,
    max_chars: int,
) -> Dict[str, str]:
    salutation = f"Hi {recipient_name}," if recipient_name else "Hi there,"
    sender_name = profile_summary.get("full_name") or "[Your Name]"
    college = profile_summary.get("college") or "university"
    dept = profile_summary.get("department") or "CS"
    skills_str = ", ".join(profile_summary.get("skills") or []) or "software engineering"
    role_phrase = role or "engineering roles"

    if template_key == "connection_request":
        # Strictly <= 300 characters: warm intro + personal detail + no referral ask
        raw_body = (
            f"{salutation} I'm {sender_name} ({dept} at {college}). "
            f"Connecting about {company} — {personal_detail}. "
            f"Would value keeping in touch as I explore {role_phrase}!"
        )
        if len(raw_body) > max_chars:
            raw_body = f"{salutation} I'm {sender_name} ({college}). {company}: {personal_detail}. Would love to connect!"
        body = enforce_character_limit(raw_body, max_chars, required_phrase=personal_detail)
        return {"subject": "", "body": body}

    if template_key == "alumni_chat":
        subject = f"Fellow {college} student — quick question on {company}"
        raw_body = (
            f"{salutation}\n\n"
            f"I'm {sender_name}, a {dept} student at {college} focusing on {skills_str}. "
            f"I noticed your work at {company} — specifically, {personal_detail}.\n\n"
            f"I'm exploring {role_phrase} and would really appreciate a brief 15-minute chat whenever "
            f"convenient to hear your perspective on the team.\n\n"
            f"Thanks so much,\n{sender_name}"
        )
        return {"subject": subject, "body": enforce_character_limit(raw_body, max_chars, required_phrase=personal_detail)}

    if template_key == "referral_request":
        subject = f"{college} {dept} student — {role_phrase} at {company}"
        raw_body = (
            f"{salutation}\n\n"
            f"I'm {sender_name}, a {dept} student at {college} working with {skills_str}. "
            f"I came across your profile while researching {company} — {personal_detail}.\n\n"
            f"I'm preparing to apply for {role_phrase} and believe my project work aligns well with the team's needs. "
            f"If you feel comfortable after reviewing my background, would you be open to a quick chat or referral?\n\n"
            f"Thank you for your time,\n{sender_name}"
        )
        return {"subject": subject, "body": enforce_character_limit(raw_body, max_chars, required_phrase=personal_detail)}

    # recruiter_follow_up
    subject = f"Following up: {role_phrase} at {company} — {sender_name}"
    raw_body = (
        f"{salutation}\n\n"
        f"Hope your week is going well. Following up on {role_phrase} at {company} — {personal_detail}.\n\n"
        f"As a {dept} candidate from {college} skilled in {skills_str}, I remain very excited about the team "
        f"and would be glad to share any extra details.\n\n"
        f"Best regards,\n{sender_name}"
    )
    return {"subject": subject, "body": enforce_character_limit(raw_body, max_chars, required_phrase=personal_detail)}


def generate_cold_outreach_message(
    *,
    template_key: str,
    target_company: str,
    personal_detail: str,
    target_role: str = "",
    recipient_name: str = "",
    profile: Optional[Dict[str, Any]] = None,
    use_ai: bool = False,
) -> Dict[str, Any]:
    """
    Generate a personalized alumni/recruiter outreach message respecting platform length
    limits, profile completeness prompts, and politeness checks. Never sends anything.
    """
    tkey = str(template_key or "").strip().lower()
    if tkey not in COLD_OUTREACH_TEMPLATES:
        raise ValueError(
            f"Unsupported template '{template_key}'. Choose one of: {', '.join(COLD_OUTREACH_TEMPLATES.keys())}."
        )

    company = str(target_company or "").strip()
    detail = str(personal_detail or "").strip()
    if not company:
        raise ValueError("Target company is required.")
    if not detail:
        raise ValueError("Please add one specific personal detail (e.g., project, post, or alumni link).")

    meta = COLD_OUTREACH_TEMPLATES[tkey]
    max_chars = int(meta["max_chars"])
    profile_info = inspect_profile_completeness_for_outreach(profile)

    draft = _build_deterministic_message(
        template_key=tkey,
        profile_summary=profile_info["summary"],
        company=company,
        role=str(target_role or "").strip(),
        recipient_name=str(recipient_name or "").strip()[:80],
        personal_detail=detail,
        max_chars=max_chars,
    )
    source = "template"

    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if use_ai and api_key:
        try:
            prompt = (
                f"Rewrite this {meta['label']} politely in <= {max_chars} characters. "
                f"Must mention '{company}' and include '{detail}'. "
                f"Never ask for a referral in the first line. Plain text only:\n{draft['body']}"
            )
            ai_text = _polish_with_ai(prompt, api_key)
            if ai_text and len(ai_text) <= max_chars:
                checks_ai = evaluate_politeness_checklist(
                    ai_text,
                    template_key=tkey,
                    company=company,
                    personal_detail=detail,
                    max_chars=max_chars,
                )
                if all(c["passed"] for c in checks_ai):
                    draft["body"] = ai_text
                    source = "ai"
        except Exception as exc:
            logger.debug(f"AI outreach polish skipped, using deterministic draft: {exc}")

    checklist = evaluate_politeness_checklist(
        draft["body"],
        template_key=tkey,
        company=company,
        personal_detail=detail,
        max_chars=max_chars,
    )

    return {
        "template_key": tkey,
        "template_label": meta["label"],
        "platform": meta["platform"],
        "has_subject": bool(meta["has_subject"]),
        "subject": draft["subject"],
        "message_body": draft["body"],
        "char_count": len(draft["body"]),
        "max_chars": max_chars,
        "remaining_chars": max_chars - len(draft["body"]),
        "source": source,
        "politeness_checklist": checklist,
        "missing_profile_fields": profile_info["missing_fields"],
        "profile_prompt": profile_info["profile_prompt"],
    }


def save_outreach_draft(
    student_id: str,
    *,
    template_key: str,
    target_company: str,
    personal_detail: str,
    message_body: str,
    subject: str = "",
    target_role: str = "",
    recipient_name: str = "",
    draft_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Save or update a student's explicit outreach draft (clipboard workflow only)."""
    sid = str(student_id or "default_student").strip() or "default_student"
    tkey = str(template_key or "").strip().lower()
    if tkey not in COLD_OUTREACH_TEMPLATES:
        raise ValueError("Invalid template_key.")

    company = str(target_company or "").strip()
    detail = str(personal_detail or "").strip()
    body = str(message_body or "").strip()
    if not company or not detail or not body:
        raise ValueError("target_company, personal_detail, and message_body are required.")

    max_chars = int(COLD_OUTREACH_TEMPLATES[tkey]["max_chars"])
    if len(body) > max_chars:
        raise ValueError(f"Draft exceeds {max_chars}-character platform limit ({len(body)} chars).")

    did = (draft_id or f"odft_{uuid.uuid4().hex[:12]}").strip()
    now_iso = datetime.now(timezone.utc).isoformat()

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_outreach_drafts_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO student_outreach_drafts (
                id, student_id, template_key, target_company, target_role,
                recipient_name, personal_detail, subject, message_body, max_chars,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                template_key = excluded.template_key,
                target_company = excluded.target_company,
                target_role = excluded.target_role,
                recipient_name = excluded.recipient_name,
                personal_detail = excluded.personal_detail,
                subject = excluded.subject,
                message_body = excluded.message_body,
                max_chars = excluded.max_chars,
                updated_at = excluded.updated_at
            WHERE student_outreach_drafts.student_id = excluded.student_id
            """,
            (
                did,
                sid,
                tkey,
                company[:120],
                str(target_role or "").strip()[:120],
                str(recipient_name or "").strip()[:120],
                detail[:240],
                str(subject or "").strip()[:180],
                body,
                max_chars,
                now_iso,
                now_iso,
            ),
        )
        conn.commit()
        return {
            "id": did,
            "student_id": sid,
            "template_key": tkey,
            "target_company": company[:120],
            "target_role": str(target_role or "").strip()[:120],
            "recipient_name": str(recipient_name or "").strip()[:120],
            "personal_detail": detail[:240],
            "subject": str(subject or "").strip()[:180],
            "message_body": body,
            "max_chars": max_chars,
            "updated_at": now_iso,
        }
    finally:
        if close_after:
            conn.close()


def list_outreach_drafts(
    student_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> List[Dict[str, Any]]:
    """Return saved drafts owned by `student_id` ordered newest first."""
    sid = str(student_id or "default_student").strip() or "default_student"
    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_outreach_drafts_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, template_key, target_company, target_role, recipient_name,
                   personal_detail, subject, message_body, max_chars, updated_at
            FROM student_outreach_drafts
            WHERE student_id = ?
            ORDER BY updated_at DESC, rowid DESC
            """,
            (sid,),
        )
        return [
            {
                "id": str(r[0]),
                "template_key": str(r[1]),
                "template_label": COLD_OUTREACH_TEMPLATES.get(str(r[1]), {}).get("label", str(r[1])),
                "target_company": str(r[2]),
                "target_role": str(r[3] or ""),
                "recipient_name": str(r[4] or ""),
                "personal_detail": str(r[5]),
                "subject": str(r[6] or ""),
                "message_body": str(r[7]),
                "max_chars": int(r[8]),
                "updated_at": str(r[9] or ""),
            }
            for r in cursor.fetchall()
        ]
    finally:
        if close_after:
            conn.close()


def delete_outreach_draft(
    student_id: str,
    draft_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> bool:
    """Delete one saved draft owned by `student_id`."""
    sid = str(student_id or "default_student").strip() or "default_student"
    did = str(draft_id or "").strip()
    if not did:
        return False

    close_after = False
    if conn is None:
        conn = _get_connection()
        close_after = True

    try:
        ensure_outreach_drafts_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM student_outreach_drafts WHERE id = ? AND student_id = ?",
            (did, sid),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        if close_after:
            conn.close()
