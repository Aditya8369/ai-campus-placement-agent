"""
Resume Section Order Guidance Service (#1133)
=============================================
Detects the reading order of main resume sections (summary, education, skills,
projects, experience, achievements) from extracted text, infers fresher vs.
experienced profile (with optional override), and generates a non-blocking
recommendation card when reordering would strengthen the resume.

Returns no suggestion (`should_show=False`) when the resume is already well
ordered or when section headings cannot be detected reliably.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

SECTION_DISPLAY_LABELS: Dict[str, str] = {
    "summary": "Summary",
    "education": "Education",
    "projects": "Projects",
    "skills": "Skills",
    "achievements": "Achievements",
    "experience": "Experience",
}

FRESHER_IDEAL_ORDER: List[str] = [
    "summary",
    "education",
    "projects",
    "skills",
    "achievements",
    "experience",
]

EXPERIENCED_IDEAL_ORDER: List[str] = [
    "summary",
    "experience",
    "projects",
    "skills",
    "achievements",
    "education",
]

_HEADING_ALIASES: Dict[str, Tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "executive summary",
        "career objective",
        "objective",
        "about me",
        "about",
        "profile",
    ),
    "education": (
        "education",
        "academic background",
        "academics",
        "qualifications",
        "academic qualifications",
        "academic credentials",
        "educational background",
    ),
    "skills": (
        "skills",
        "technical skills",
        "skills & tools",
        "skills and tools",
        "core competencies",
        "technologies",
        "tech stack",
        "key skills",
        "competencies",
    ),
    "projects": (
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "portfolio projects",
        "software projects",
        "technical projects",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
        "internships",
        "internship experience",
        "experience & internships",
    ),
    "achievements": (
        "achievements",
        "awards",
        "honors",
        "honors & awards",
        "honours & awards",
        "awards & achievements",
        "accomplishments",
        "certifications & achievements",
        "certifications",
        "extracurricular activities",
    ),
}

_ALIAS_TO_KEY: Dict[str, str] = {
    alias: sec_key
    for sec_key, aliases in _HEADING_ALIASES.items()
    for alias in aliases
}

_DECORATOR_PREFIX_RE = re.compile(r"^(?:[\s#*_~=>\-•·●|]+|\d+[.)]\s+)+")
_DECORATOR_SUFFIX_RE = re.compile(r"[\s:\-=•·|]+$")
_MULTI_SPACE_RE = re.compile(r"\s+")

_EXPLICIT_YEARS_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:professional\s+|industry\s+|software\s+|work\s+)?experience\b",
    re.IGNORECASE,
)
_YEAR_RANGE_RE = re.compile(
    r"\b(20\d{2}|19\d{2})\s*[-–—to]+\s*(20\d{2}|19\d{2}|present|current|now)\b",
    re.IGNORECASE,
)
_INTERN_OR_FRESHER_CUE_RE = re.compile(
    r"\b(?:intern|internship|trainee|apprentice|fellow|volunteer|campus\s+ambassador|"
    r"club|no\s+work\s+experience|none\s+yet|n/a|fresher|fresh\s+graduate)\b",
    re.IGNORECASE,
)
_SENIOR_TITLE_RE = re.compile(
    r"\b(?:senior\s+software|staff\s+engineer|principal\s+engineer|tech\s+lead|"
    r"team\s+lead|engineering\s+manager|full[- ]time\s+developer)\b",
    re.IGNORECASE,
)


def _normalize_heading_candidate(line: str) -> str:
    from utils.resume_heading_normalizer import normalize_heading_text

    return normalize_heading_text(line)


def detect_resume_section_order(resume_text: str) -> Dict[str, Any]:
    """
    Detects ordered canonical main headings and section content slices from resume text.
    Marks detection unreliable when fewer than 2 headings or minimal body text are found.
    """
    from utils.resume_heading_normalizer import DIVIDER_LINE_RE, match_section_heading

    raw = (resume_text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if len(raw) < 40:
        return {
            "reliable": False,
            "detected_order": [],
            "detected_labels": [],
            "section_contents": {},
            "raw_headings": {},
        }

    # Excess Unicode replacement chars usually indicate corrupt PDF font extraction
    if raw.count("\ufffd") > 3:
        return {
            "reliable": False,
            "detected_order": [],
            "detected_labels": [],
            "section_contents": {},
            "raw_headings": {},
        }

    lines = raw.split("\n")
    matches: List[Tuple[int, str, str]] = []
    seen_keys: set[str] = set()

    for line_idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if not stripped or len(stripped) > 95:
            continue
        sec_key: Optional[str] = None
        candidate = _normalize_heading_candidate(stripped)
        if candidate and len(candidate.split()) <= 6:
            sec_key = _ALIAS_TO_KEY.get(candidate)
        if not sec_key:
            matched = match_section_heading(stripped, allow_inline_colon=False)
            if matched:
                raw_sec = matched[0]
                if raw_sec == "certifications":
                    sec_key = "achievements"
                elif raw_sec in SECTION_DISPLAY_LABELS:
                    sec_key = raw_sec
        if sec_key and sec_key not in seen_keys:
            seen_keys.add(sec_key)
            matches.append((line_idx, sec_key, stripped))

    if len(matches) < 2:
        return {
            "reliable": False,
            "detected_order": [m[1] for m in matches],
            "detected_labels": [SECTION_DISPLAY_LABELS[m[1]] for m in matches],
            "section_contents": {},
            "raw_headings": {m[1]: m[2] for m in matches},
        }

    section_contents: Dict[str, str] = {}
    non_empty_sections = 0
    for idx, (start_line, sec_key, _raw_heading) in enumerate(matches):
        end_line = matches[idx + 1][0] if idx + 1 < len(matches) else len(lines)
        body_lines = list(lines[start_line + 1:end_line])
        while body_lines and (not body_lines[0].strip() or DIVIDER_LINE_RE.match(body_lines[0].strip())):
            body_lines.pop(0)
        while body_lines and (not body_lines[-1].strip() or DIVIDER_LINE_RE.match(body_lines[-1].strip())):
            body_lines.pop()
        body = "\n".join(body_lines).strip()
        section_contents[sec_key] = body
        if len(body.split()) >= 2:
            non_empty_sections += 1

    # Require real resume content across multiple detected sections so random word lists don't trigger
    total_body_words = sum(len(v.split()) for v in section_contents.values())
    if non_empty_sections < 2 or total_body_words < 12:
        return {
            "reliable": False,
            "detected_order": [m[1] for m in matches],
            "detected_labels": [SECTION_DISPLAY_LABELS[m[1]] for m in matches],
            "section_contents": section_contents,
            "raw_headings": {m[1]: m[2] for m in matches},
        }

    detected_order = [m[1] for m in matches]
    return {
        "reliable": True,
        "detected_order": detected_order,
        "detected_labels": [SECTION_DISPLAY_LABELS[k] for k in detected_order],
        "section_contents": section_contents,
        "raw_headings": {m[1]: m[2] for m in matches},
    }


def infer_candidate_profile(
    resume_text: str,
    section_contents: Dict[str, str],
    profile_type: Optional[str] = None,
    years_of_experience: Optional[float] = None,
) -> str:
    """
    Infers whether a resume belongs to a 'fresher' or 'experienced' candidate.
    """
    if profile_type:
        cleaned = str(profile_type).strip().lower()
        if cleaned in ("fresher", "experienced"):
            return cleaned

    if years_of_experience is not None:
        try:
            return "experienced" if float(years_of_experience) >= 1.5 else "fresher"
        except (TypeError, ValueError):
            pass

    exp_text = (section_contents.get("experience") or "").strip()
    summary_text = (section_contents.get("summary") or "").strip()

    for match in _EXPLICIT_YEARS_RE.finditer(f"{summary_text}\n{exp_text}"):
        try:
            if float(match.group(1)) >= 1.5:
                return "experienced"
        except ValueError:
            pass

    if not exp_text or len(exp_text.split()) < 8:
        return "fresher"

    # Estimate non-internship duration inside the Experience section
    current_year = datetime.now(timezone.utc).year
    total_years = 0
    for m in _YEAR_RANGE_RE.finditer(exp_text):
        start_y = int(m.group(1))
        end_raw = m.group(2).lower()
        end_y = current_year if end_raw in ("present", "current", "now") else int(end_raw)
        if end_y >= start_y:
            total_years = max(total_years, end_y - start_y)

    has_intern_or_fresher = bool(_INTERN_OR_FRESHER_CUE_RE.search(exp_text))
    has_senior_title = bool(_SENIOR_TITLE_RE.search(exp_text))

    if has_senior_title:
        return "experienced"
    if total_years >= 2 and not has_intern_or_fresher:
        return "experienced"
    if total_years >= 3:
        return "experienced"
    return "fresher"


def _is_fresher_order_good(detected_order: List[str]) -> bool:
    """Checks whether fresher sections match Education -> Projects -> Skills -> Achievements (-> Experience)."""
    order_for_present = [sec for sec in FRESHER_IDEAL_ORDER if sec in detected_order]
    return detected_order == order_for_present


def _is_experienced_order_good(detected_order: List[str]) -> bool:
    """
    Checks whether an experienced candidate places Summary (if present) first and
    Experience ahead of Education, Projects, Skills, and Achievements.
    """
    if "summary" in detected_order and detected_order[0] != "summary":
        return False
    if "experience" in detected_order:
        exp_idx = detected_order.index("experience")
        expected_min_idx = 1 if ("summary" in detected_order) else 0
        if exp_idx != expected_min_idx:
            return False
    if "education" in detected_order and "projects" in detected_order:
        if detected_order.index("education") < detected_order.index("projects"):
            return False
    return True


def analyze_resume_section_order(
    resume_text: str,
    *,
    profile_type: Optional[str] = None,
    years_of_experience: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Evaluates detected section order against fresher or experienced best practices
    and returns non-blocking recommendation metadata.
    """
    detection = detect_resume_section_order(resume_text)
    if not detection["reliable"]:
        return {
            "detected": False,
            "reliable": False,
            "should_show": False,
            "profile_type": None,
            "detected_order": detection["detected_order"],
            "detected_labels": detection["detected_labels"],
            "recommended_order": [],
            "recommended_labels": [],
            "reason": "",
        }

    detected_order = detection["detected_order"]
    resolved_profile = infer_candidate_profile(
        resume_text=resume_text,
        section_contents=detection["section_contents"],
        profile_type=profile_type,
        years_of_experience=years_of_experience,
    )

    if resolved_profile == "fresher":
        in_good_order = _is_fresher_order_good(detected_order)
        recommended_order = [sec for sec in FRESHER_IDEAL_ORDER if sec in detected_order]
        if in_good_order:
            reason = ""
        elif "experience" in detected_order and "projects" in detected_order and (
            detected_order.index("experience") < detected_order.index("projects")
        ):
            reason = (
                "Put Education, Projects, and Skills ahead of Experience so recruiters "
                "immediately see your technical strengths rather than limited work history."
            )
        else:
            reason = (
                "Lead with Education, Projects, Skills, and Achievements so campus recruiters "
                "scan your core fresher qualifications first."
            )
    else:
        in_good_order = _is_experienced_order_good(detected_order)
        recommended_order = [sec for sec in EXPERIENCED_IDEAL_ORDER if sec in detected_order]
        if in_good_order:
            reason = ""
        else:
            reason = (
                "Move Work Experience near the top (ahead of Education) so hiring teams see "
                "your industry impact within the first few seconds."
            )

    return {
        "detected": True,
        "reliable": True,
        "should_show": not in_good_order,
        "profile_type": resolved_profile,
        "detected_order": detected_order,
        "detected_labels": [SECTION_DISPLAY_LABELS[s] for s in detected_order],
        "recommended_order": recommended_order,
        "recommended_labels": [SECTION_DISPLAY_LABELS[s] for s in recommended_order],
        "reason": reason,
    }
