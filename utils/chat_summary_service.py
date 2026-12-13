"""
Shareable Chat Summary Service (utils/chat_summary_service.py)
==============================================================
Formats a concise, messaging-app-friendly placement summary containing
the on-screen ATS score, top strengths, and top 3 most important fixes.
Excludes resume text and contact details by default, with an opt-in
student name option.
"""

import re
from typing import Any, Dict, List, Optional

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s().-]{6,}\d)")
_URL_RE = re.compile(r"(?:https?://\S+|www\.\S+|linkedin\.com/\S+|github\.com/\S+)", re.IGNORECASE)


def strip_contact_details(text: Any) -> str:
    """Remove emails, phone numbers, and URLs from a string."""
    if text is None:
        return ""
    cleaned = str(text)
    cleaned = _EMAIL_RE.sub("[redacted]", cleaned)
    cleaned = _URL_RE.sub("[link removed]", cleaned)
    cleaned = _PHONE_RE.sub("[redacted]", cleaned)
    return " ".join(cleaned.split()).strip()


def _extract_top_fixes(results: Dict[str, Any], limit: int = 3) -> List[str]:
    resume_analysis = results.get("resume_analysis") or {}
    job_match = results.get("job_match") or results.get("job_compatibility") or {}

    candidates: List[str] = []
    for item in resume_analysis.get("weaknesses") or []:
        if item and str(item).strip():
            candidates.append(str(item).strip())
    for item in resume_analysis.get("formatting_suggestions") or []:
        if item and str(item).strip():
            candidates.append(str(item).strip())
    for item in resume_analysis.get("grammar_suggestions") or []:
        if item and str(item).strip():
            candidates.append(str(item).strip())

    missing_skills = job_match.get("missing_skills") or []
    if missing_skills:
        top_missing = ", ".join(str(s).strip() for s in missing_skills[:4] if str(s).strip())
        if top_missing:
            candidates.append(f"Add missing role skills: {top_missing}")

    seen = set()
    fixes: List[str] = []
    for raw in candidates:
        safe = strip_contact_details(raw)
        key = safe.lower()
        if safe and key not in seen:
            seen.add(key)
            fixes.append(safe)
        if len(fixes) >= limit:
            break
    return fixes


def build_chat_summary(
    analysis_record: Dict[str, Any],
    student_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build a concise chat-ready summary matching on-screen results.
    Excludes resume text and contact details by default; includes student_name
    only when explicitly supplied.
    """
    record = analysis_record or {}
    results = record.get("results") or {}
    resume_analysis = results.get("resume_analysis") or {}
    job_match = results.get("job_match") or results.get("job_compatibility") or {}

    company = strip_contact_details(record.get("company_name") or "Target Role")
    ats_score = resume_analysis.get("ats_score", 0)
    try:
        ats_score_val = int(round(float(ats_score)))
    except (ValueError, TypeError):
        ats_score_val = 0

    match_pct = job_match.get("match_score") or job_match.get("overall_match_percentage")
    match_str = ""
    if match_pct is not None and match_pct != "":
        try:
            match_str = f" | Job Match: {int(round(float(match_pct)))}%"
        except (ValueError, TypeError):
            match_str = ""

    raw_strengths = resume_analysis.get("strengths") or []
    strengths = [
        strip_contact_details(s)
        for s in raw_strengths
        if s and strip_contact_details(s)
    ][:3]

    top_fixes = _extract_top_fixes(results, limit=3)

    lines: List[str] = [f"*Resume Check ({company})*"]
    clean_name = strip_contact_details(student_name or "")
    if clean_name:
        lines.append(f"Student: {clean_name}")

    lines.append(f"Score: {ats_score_val}/100{match_str}")
    lines.append("")
    lines.append("Top Strengths:")
    if strengths:
        for s in strengths:
            lines.append(f"- {s}")
    else:
        lines.append("- None highlighted yet")

    lines.append("")
    lines.append("Top 3 Fixes:")
    if top_fixes:
        for idx, fix in enumerate(top_fixes, start=1):
            lines.append(f"{idx}. {fix}")
    else:
        lines.append("1. No critical fixes flagged")

    summary_text = "\n".join(lines)
    return {
        "summary_text": summary_text,
        "ats_score": ats_score_val,
        "company_name": company,
        "strengths": strengths,
        "top_fixes": top_fixes,
        "includes_name": bool(clean_name),
        "excludes_contact_and_resume": True,
    }
