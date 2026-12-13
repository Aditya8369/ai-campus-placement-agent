"""
Grounded Resume Summary Advisor (utils/resume_summary_advisor.py)
=================================================================
Critiques an existing resume summary for length, specificity, and role
relevance; warns about common cliches with concrete replacements; and
generates 3 grounded alternative summaries using ONLY facts present in
the resume text and the selected target role, within a configurable length.
"""

import re
from typing import Any, Dict, List, Optional

import config
from utils.resume_section_parser import parse_resume_sections

try:
    from utils.readme_generator_service import KNOWN_TECHNOLOGIES
except Exception:
    KNOWN_TECHNOLOGIES = [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Go", "Rust", "SQL",
        "HTML", "CSS", "React", "Next.js", "Node.js", "Express", "Flask", "Django",
        "FastAPI", "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Kubernetes", "AWS",
        "Git", "Pandas", "NumPy", "Scikit-learn", "TensorFlow", "PyTorch",
    ]

CLICHE_REPLACEMENTS: Dict[str, str] = {
    "hard-working": "Replace with a concrete deliverable or workload metric (e.g., 'delivered 3 REST services on schedule').",
    "hardworking": "Replace with a concrete deliverable or workload metric (e.g., 'shipped 4 production features').",
    "team player": "Replace with specific collaboration evidence (e.g., 'collaborated with 4 peers via Git PR reviews').",
    "go-getter": "Replace with an initiative you started (e.g., 'initiated automated testing that caught 15 regressions').",
    "self-starter": "Replace with an independent project you built end-to-end.",
    "detail-oriented": "Replace with a quality/accuracy outcome (e.g., 'wrote unit tests achieving 90% coverage').",
    "fast learner": "Replace with a tool or stack you adopted and applied in a project.",
    "think outside the box": "Replace with a concrete problem you solved and how.",
    "results-driven": "Replace with an actual measured result (e.g., 'reduced query latency by 35%').",
    "passionate": "Replace with the specific domain or projects you have built.",
}

_METRIC_TOKEN_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|\+|x\b|ms\b|s\b|users?\b|projects?\b|apis?\b|hrs?\b)",
    re.IGNORECASE,
)


def _extract_verified_skills(resume_text: str) -> List[str]:
    found: List[str] = []
    seen = set()
    for tech in KNOWN_TECHNOLOGIES:
        pattern = rf"(?<![a-zA-Z0-9_]){re.escape(tech)}(?![a-zA-Z0-9_])"
        if re.search(pattern, resume_text, re.IGNORECASE) and tech.lower() not in seen:
            seen.add(tech.lower())
            found.append(tech)
    return found


def _extract_verified_metrics(resume_text: str) -> List[str]:
    seen = set()
    metrics: List[str] = []
    for m in _METRIC_TOKEN_RE.finditer(resume_text):
        tok = " ".join(m.group(0).split())
        if tok.lower() not in seen:
            seen.add(tok.lower())
            metrics.append(tok)
    return metrics


def _detect_cliches(summary_text: str) -> List[Dict[str, str]]:
    warnings: List[Dict[str, str]] = []
    lowered = summary_text.lower()
    for phrase, replacement in CLICHE_REPLACEMENTS.items():
        if re.search(rf"(?<![a-zA-Z]){re.escape(phrase)}(?![a-zA-Z])", lowered):
            warnings.append({
                "cliche": phrase,
                "warning": f"'{phrase}' is a vague cliche that recruiters often skim past.",
                "replacement": replacement,
            })
    return warnings


def _trim_to_limits(text: str, max_words: int, max_chars: int) -> str:
    words = text.split()
    if len(words) > max_words:
        words = words[:max_words]
    trimmed = " ".join(words).strip()
    if len(trimmed) > max_chars:
        trimmed = trimmed[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",;:") + "."
    if trimmed and trimmed[-1] not in ".!?":
        if len(trimmed) + 1 <= max_chars:
            trimmed += "."
    return trimmed


def _critique_existing_summary(
    summary_text: str,
    target_role: str,
    verified_skills: List[str],
    max_words: int,
) -> Dict[str, Any]:
    words = summary_text.split()
    word_count = len(words)
    char_count = len(summary_text)

    if word_count < 15:
        length_status = "too_short"
        length_feedback = f"Too brief ({word_count} words). Aim for 20-{max_words} words covering your focus, skills, and target role."
    elif word_count > max_words:
        length_status = "too_long"
        length_feedback = f"Too long ({word_count} words; limit is {max_words}). Trim filler so recruiters can scan it in 5 seconds."
    else:
        length_status = "good"
        length_feedback = f"Good length ({word_count} words, within {max_words}-word limit)."

    summary_lower = summary_text.lower()
    skills_in_summary = [s for s in verified_skills if s.lower() in summary_lower]
    has_metric = bool(_METRIC_TOKEN_RE.search(summary_text))
    if skills_in_summary or has_metric:
        specificity_status = "good"
        specificity_feedback = "Includes concrete skills or measurable details."
    else:
        specificity_status = "needs_work"
        specificity_feedback = "Lacks specific technologies or measurable outcomes from your resume."

    role_tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9]+", target_role or "") if len(t) >= 3]
    role_hits = [t for t in role_tokens if t in summary_lower]
    if not role_tokens or role_hits:
        relevance_status = "good"
        relevance_feedback = f"Aligned with target role ({target_role})." if target_role else "Clear role focus."
    else:
        relevance_status = "needs_work"
        relevance_feedback = f"Does not mention '{target_role}' or related role keywords."

    return {
        "word_count": word_count,
        "char_count": char_count,
        "length_status": length_status,
        "length_feedback": length_feedback,
        "specificity_status": specificity_status,
        "specificity_feedback": specificity_feedback,
        "relevance_status": relevance_status,
        "relevance_feedback": relevance_feedback,
    }


def _generate_grounded_alternatives(
    resume_text: str,
    target_role: str,
    verified_skills: List[str],
    verified_metrics: List[str],
    max_words: int,
    max_chars: int,
) -> List[Dict[str, str]]:
    """
    Build 3 grounded summary alternatives using ONLY facts extracted from
    `resume_text` and the selected `target_role`.
    """
    role_label = (target_role or "Software Engineer").strip()
    skills_str = ", ".join(verified_skills[:4]) if verified_skills else ""
    extra_skills_str = ", ".join(verified_skills[:5]) if verified_skills else ""
    metric_str = verified_metrics[0] if verified_metrics else ""

    # Variant 1: Skills-First
    if skills_str:
        v1_raw = f"Aspiring {role_label} with hands-on experience in {skills_str}."
    else:
        v1_raw = f"Candidate targeting {role_label} roles."
    if metric_str:
        v1_raw += f" Demonstrated outcomes including {metric_str} across resume projects."

    # Variant 2: Project / Impact-Focused
    parsed = parse_resume_sections(resume_text)
    sections = parsed.get("sections") or {}
    proj_lines = [ln.strip("•- \t") for ln in (sections.get("projects") or "").splitlines() if ln.strip()]
    exp_lines = [ln.strip("•- \t") for ln in (sections.get("experience") or "").splitlines() if ln.strip()]
    evidence_snippet = (exp_lines[0] if exp_lines else (proj_lines[0] if proj_lines else "")).strip()
    if evidence_snippet:
        evidence_words = " ".join(evidence_snippet.split()[:18]).rstrip(".,;:")
        v2_raw = f"{role_label} candidate. Resume highlight: {evidence_words}."
    elif skills_str:
        v2_raw = f"{role_label} candidate applying {skills_str} in academic and personal work."
    else:
        v2_raw = f"Focused on {role_label} opportunities."

    # Variant 3: Role-Aligned Concise Pitch
    if extra_skills_str and metric_str:
        v3_raw = f"Targeting {role_label} opportunities using {extra_skills_str}, backed by {metric_str} in documented work."
    elif extra_skills_str:
        v3_raw = f"Targeting {role_label} opportunities with verified background in {extra_skills_str}."
    else:
        v3_raw = f"Preparing for {role_label} opportunities."

    return [
        {
            "style": "Skills-First",
            "text": _trim_to_limits(v1_raw, max_words=max_words, max_chars=max_chars),
        },
        {
            "style": "Evidence-Focused",
            "text": _trim_to_limits(v2_raw, max_words=max_words, max_chars=max_chars),
        },
        {
            "style": "Role-Aligned",
            "text": _trim_to_limits(v3_raw, max_words=max_words, max_chars=max_chars),
        },
    ]


def analyze_resume_summary(
    resume_text: str,
    target_role: str = "Software Developer",
    max_words: Optional[int] = None,
    max_chars: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Critique an existing resume summary (or suggest adding one if missing),
    flag cliches with concrete replacements, and generate 3 grounded alternatives.
    """
    word_limit = max(10, int(max_words if max_words is not None else getattr(config, "RESUME_SUMMARY_MAX_WORDS", 60)))
    char_limit = max(60, int(max_chars if max_chars is not None else getattr(config, "RESUME_SUMMARY_MAX_CHARS", 380)))

    clean_resume = (resume_text or "").strip()
    parsed = parse_resume_sections(clean_resume)
    existing_summary = (parsed.get("sections") or {}).get("summary", "").strip()

    verified_skills = _extract_verified_skills(clean_resume)
    verified_metrics = _extract_verified_metrics(clean_resume)
    alternatives = _generate_grounded_alternatives(
        clean_resume,
        target_role=target_role,
        verified_skills=verified_skills,
        verified_metrics=verified_metrics,
        max_words=word_limit,
        max_chars=char_limit,
    )

    if not existing_summary:
        return {
            "has_summary": False,
            "existing_summary": "",
            "missing_summary_suggestion": (
                "No summary section was found at the top of your resume. "
                "Adding a concise 2-3 sentence summary helps recruiters quickly see your target role and verified skills."
            ),
            "critique": None,
            "cliche_warnings": [],
            "alternatives": alternatives,
            "max_words": word_limit,
            "max_chars": char_limit,
            "verified_skills": verified_skills,
        }

    critique = _critique_existing_summary(
        existing_summary,
        target_role=target_role,
        verified_skills=verified_skills,
        max_words=word_limit,
    )
    cliches = _detect_cliches(existing_summary)

    return {
        "has_summary": True,
        "existing_summary": existing_summary,
        "missing_summary_suggestion": "",
        "critique": critique,
        "cliche_warnings": cliches,
        "alternatives": alternatives,
        "max_words": word_limit,
        "max_chars": char_limit,
        "verified_skills": verified_skills,
    }
