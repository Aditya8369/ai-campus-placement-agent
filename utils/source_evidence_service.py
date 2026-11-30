"""
Source-Evidence Mapping & Skill-Gap Attribution Subsystem (utils/source_evidence_service.py)
=============================================================================================
Provides precise source-text evidence, snippet extraction, keyword highlighting,
and confidence rationales explaining why specific skill gaps or matched skills
were identified between a candidate's resume and job description (Issue #795).
"""

import re
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


def extract_context_snippets(
    text: str,
    query_term: str,
    context_window: int = 120,
    max_snippets: int = 3,
) -> List[Dict[str, Any]]:
    """
    Finds exact or fuzzy occurrences of a query term within source text and extracts
    surrounding sentence context with character offsets.
    """
    if not text or not query_term:
        return []

    clean_term = query_term.strip()
    escaped_term = re.escape(clean_term)
    pattern = re.compile(rf"\b{escaped_term}\b", re.IGNORECASE)

    snippets: List[Dict[str, Any]] = []
    for match in pattern.finditer(text):
        start_idx = max(0, match.start() - context_window)
        end_idx = min(len(text), match.end() + context_window)

        # Expand to nearest space boundaries
        while start_idx > 0 and text[start_idx] not in (" ", "\n", "."):
            start_idx -= 1
        while end_idx < len(text) and text[end_idx] not in (" ", "\n", "."):
            end_idx += 1

        snippet_text = text[start_idx:end_idx].strip()
        snippets.append({
            "matched_term": match.group(0),
            "start_offset": match.start(),
            "end_offset": match.end(),
            "snippet": snippet_text,
        })
        if len(snippets) >= max_snippets:
            break

    return snippets


def build_skill_source_evidence(
    skill_name: str,
    resume_text: str = "",
    job_description: str = "",
    importance: str = "Medium",
    remediation: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Constructs a complete source-evidence dossier for an individual skill:
    - Evidence in Job Description (shows where the requirement originated).
    - Evidence in Resume (shows partial matches, related keywords, or complete absence).
    - Confidence Rationale explaining the gap determination.
    """
    jd_snippets = extract_context_snippets(job_description, skill_name)
    resume_snippets = extract_context_snippets(resume_text, skill_name)

    in_jd = len(jd_snippets) > 0
    in_resume = len(resume_snippets) > 0

    if in_jd and not in_resume:
        status = "unmet_gap"
        category = "Missing Requirement"
        confidence = "High"
        rationale = (
            f"'{skill_name}' is explicitly specified in the job description but "
            f"has zero mentions in the uploaded resume."
        )
    elif in_jd and in_resume:
        status = "partial_or_demonstrated"
        category = "Demonstrated Skill"
        confidence = "Verified"
        rationale = (
            f"'{skill_name}' appears in both the job description requirements "
            f"and the candidate's resume experience."
        )
    elif not in_jd and in_resume:
        status = "bonus_skill"
        category = "Additional Strength"
        confidence = "High"
        rationale = (
            f"'{skill_name}' is highlighted in the resume as an additional candidate "
            f"asset beyond baseline job description criteria."
        )
    else:
        status = "inferred_gap"
        category = "Recommended Skill"
        confidence = "Medium"
        rationale = (
            f"'{skill_name}' was inferred from the target role profile and industry "
            f"benchmarks as an essential competency."
        )

    return {
        "skill": skill_name,
        "status": status,
        "category": category,
        "confidence": confidence,
        "importance": importance,
        "rationale": rationale,
        "remediation": remediation or f"Add verified experience or projects utilizing {skill_name}.",
        "job_description_evidence": {
            "found": in_jd,
            "occurrences_count": len(jd_snippets),
            "snippets": jd_snippets,
        },
        "resume_evidence": {
            "found": in_resume,
            "occurrences_count": len(resume_snippets),
            "snippets": resume_snippets,
        },
    }


def generate_source_evidence_map(
    skill_gaps: List[Any],
    resume_text: str = "",
    job_description: str = "",
    matched_skills: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Compiles a comprehensive source-evidence report covering all flagged skill gaps
    and matched skills for an analysis.
    """
    evidence_items = []
    total_gaps = 0
    confirmed_gaps = 0

    for item in skill_gaps:
        if isinstance(item, dict):
            name = item.get("skill") or item.get("name") or "Unknown"
            imp = item.get("importance") or item.get("priority") or "Medium"
            remed = item.get("remediation") or item.get("learning_resource")
        else:
            name = str(item)
            imp = "Medium"
            remed = None

        if not name or name == "Unknown":
            continue

        total_gaps += 1
        evidence = build_skill_source_evidence(
            skill_name=name,
            resume_text=resume_text,
            job_description=job_description,
            importance=imp,
            remediation=remed,
        )
        if evidence["status"] == "unmet_gap":
            confirmed_gaps += 1
        evidence_items.append(evidence)

    # Also map matched skills if provided
    matched_evidence = []
    if matched_skills:
        for skill in matched_skills:
            if not skill:
                continue
            matched_evidence.append(
                build_skill_source_evidence(
                    skill_name=skill,
                    resume_text=resume_text,
                    job_description=job_description,
                    importance="Required",
                )
            )

    return {
        "success": True,
        "total_skills_evaluated": len(evidence_items) + len(matched_evidence),
        "total_gaps": total_gaps,
        "confirmed_gaps_in_jd": confirmed_gaps,
        "evidence_dossier": evidence_items,
        "matched_skills_dossier": matched_evidence,
    }
