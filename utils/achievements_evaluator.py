"""
Achievements, Leadership & Extracurricular Evaluator
====================================================
Detects achievements, leadership roles, hackathons, clubs, and extracurricular
activities in resume text; checks whether each states a role, outcome, and
time frame; flags vague entries with concrete improvements; and ranks entries
by relevance to the selected target role.
"""

import re
from typing import Any, Dict, List, Optional

_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:achievements?|awards?(?:\s*(?:&|and)\s*honors?)?|honors?|leadership|"
    r"positions?\s+of\s+responsibility|extracurricular(?:\s+activities)?|"
    r"co-?curricular(?:\s+activities)?|clubs?(?:\s*(?:&|and)\s*societies)?|"
    r"activities|volunteering|community)\s*[:\-]?\s*$",
    re.IGNORECASE,
)

_OTHER_SECTION_RE = re.compile(
    r"^\s*(?:summary|objective|education|skills|technical\s+skills|experience|"
    r"work\s+experience|projects?|certifications?|publications?)\s*[:\-]?\s*$",
    re.IGNORECASE,
)

_ENTRY_CUE_RE = re.compile(
    r"\b(?:hackathon|coding\s+club|gdsc|ieee|acm|nss|ncc|president|vice\s+president|"
    r"secretary|treasurer|captain|coordinator|organizer|lead|volunteer|mentored|"
    r"award|prize|winner|runner[\s-]?up|finalist|scholarship|participated|attended|"
    r"fest|symposium|competition|contest|club|society)\b",
    re.IGNORECASE,
)

_VAGUE_PHRASE_RE = re.compile(
    r"\b(?:participated\s+in\s+(?:various\s+)?events?|member\s+of\s+(?:the\s+)?[a-z\s]*club|"
    r"attended\s+(?:several\s+|various\s+)?(?:events?|workshops?|hackathons?|seminars?)|"
    r"helped\s+(?:in|with)\s+(?:events?|fest)|volunteered\s+(?:at|in)\s+(?:college\s+)?events?)\b",
    re.IGNORECASE,
)

_ROLE_RE = re.compile(
    r"\b(?:president|vice[\s-]?president|secretary|treasurer|captain|lead|head|"
    r"coordinator|organizer|founder|co-founder|mentor|chair|winner|runner[\s-]?up|"
    r"finalist|led|organized|managed|built|developed|designed|founded|coordinated|"
    r"mentored|represented|secured)\b",
    re.IGNORECASE,
)

_OUTCOME_RE = re.compile(
    r"(?:\b(?:1st|2nd|3rd|first|second|third|top\s+\d+|winner|won|finalist|gold|silver|"
    r"bronze|awarded|selected|shortlisted|raised|grew|increased|reduced|published)\b|"
    r"\b\d+(?:\.\d+)?\s*(?:%|\+|teams?|participants?|students?|members?|attendees?|users?|projects?|lakhs?|k)\b|"
    r"[$₹€£]\s*\d+)",
    re.IGNORECASE,
)

_TIMEFRAME_RE = re.compile(
    r"(?:\b(?:19|20)\d{2}\b|"
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{2,4}\b|"
    r"\b(?:spring|summer|fall|winter|semester|sem)\s*(?:\d+|20\d{2})?\b|"
    r"\b\d+\s*(?:hours?|hrs?|days?|weeks?|months?|years?|yrs?)\b|"
    r"\bannual\b)",
    re.IGNORECASE,
)

_TECHNICAL_ROLE_KEYWORDS = {
    "hackathon", "coding", "dsa", "acm", "icpc", "gdsc", "ieee", "github",
    "open source", "api", "web", "app", "ml", "ai", "data", "cloud", "docker",
    "python", "java", "c++", "react", "built", "developed", "engineered",
}


def _extract_candidate_entries(resume_text: str) -> List[str]:
    if not resume_text or not isinstance(resume_text, str):
        return []

    entries: List[str] = []
    seen = set()
    in_target_section = False

    for raw_line in resume_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if _SECTION_HEADING_RE.match(line):
            in_target_section = True
            continue
        if _OTHER_SECTION_RE.match(line):
            in_target_section = False
            continue

        cleaned = re.sub(r"^[•‣⁃◦▪●\-\*\d\.)\s]+", "", line).strip()
        if len(cleaned) < 6:
            continue

        if in_target_section or _ENTRY_CUE_RE.search(cleaned) or _VAGUE_PHRASE_RE.search(cleaned):
            key = cleaned.lower()
            if key not in seen:
                seen.add(key)
                entries.append(cleaned)

    return entries


def _relevance_score(entry_text: str, target_role: str, specificity_count: int) -> int:
    lowered = entry_text.lower()
    score = specificity_count * 10
    role_tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9]+", target_role or "") if len(t) >= 3]
    for tok in role_tokens:
        if tok in lowered:
            score += 20
    for kw in _TECHNICAL_ROLE_KEYWORDS:
        if kw in lowered:
            score += 6
    if any(w in lowered for w in ("lead", "president", "coordinator", "organized", "mentored")):
        score += 5
    return score


def evaluate_achievements_and_leadership(
    resume_text: str,
    target_role: str = "Software Developer",
) -> Dict[str, Any]:
    """
    Detect achievements, leadership roles, and extracurriculars; evaluate
    role/outcome/timeframe specificity; flag vague entries; and rank by relevance.
    """
    raw_entries = _extract_candidate_entries(resume_text)
    if not raw_entries:
        return {
            "has_entries": False,
            "entry_count": 0,
            "vague_count": 0,
            "specific_count": 0,
            "entries": [],
            "empty_section_suggestion": (
                "No achievements, leadership roles, or extracurricular activities were detected. "
                "For fresher resumes, add 2-3 items (hackathons, clubs, volunteering, awards) "
                "and include your exact role, measurable outcome, and time frame."
            ),
        }

    evaluated: List[Dict[str, Any]] = []
    for text in raw_entries:
        has_role = bool(_ROLE_RE.search(text))
        has_outcome = bool(_OUTCOME_RE.search(text))
        has_timeframe = bool(_TIMEFRAME_RE.search(text))
        has_vague_phrase = bool(_VAGUE_PHRASE_RE.search(text))

        missing: List[str] = []
        if not has_role:
            missing.append("role")
        if not has_outcome:
            missing.append("outcome")
        if not has_timeframe:
            missing.append("time frame")

        is_vague = has_vague_phrase or len(missing) >= 2
        specificity_count = int(has_role) + int(has_outcome) + int(has_timeframe)

        if is_vague or missing:
            parts = []
            if not has_role:
                parts.append("your specific role (e.g., Team Lead / Backend Developer)")
            if not has_outcome:
                parts.append("a concrete outcome (e.g., Top 5 of 60 teams, or 150+ attendees)")
            if not has_timeframe:
                parts.append("a time frame (e.g., Mar 2025 or 2024-2025)")
            suggestion = "Make this specific by adding " + ", ".join(parts) + "."
        else:
            suggestion = "Strong, specific entry covering role, outcome, and time frame."

        evaluated.append({
            "text": text,
            "has_role": has_role,
            "has_outcome": has_outcome,
            "has_timeframe": has_timeframe,
            "missing_elements": missing,
            "is_vague": is_vague,
            "status": "vague" if is_vague else "specific",
            "suggestion": suggestion,
            "relevance_score": _relevance_score(text, target_role, specificity_count),
        })

    evaluated.sort(key=lambda item: (-item["relevance_score"], item["is_vague"]))
    for rank, item in enumerate(evaluated, start=1):
        item["relevance_rank"] = rank

    vague_count = sum(1 for item in evaluated if item["is_vague"])
    return {
        "has_entries": True,
        "entry_count": len(evaluated),
        "vague_count": vague_count,
        "specific_count": len(evaluated) - vague_count,
        "entries": evaluated,
        "empty_section_suggestion": "",
    }
