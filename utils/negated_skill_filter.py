"""Utilities for filtering out negated or disclaimed skills in resume text.

Ensures that phrases like "no experience with Docker", "familiarity with Python
but not Kubernetes", or "excluding Java" do not cause negated skills to be
counted as claimed skills during resume parsing and ATS matching.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


NEGATION_PREFIX_PATTERNS: Tuple[str, ...] = (
    r"\bno\s+(?:prior\s+|practical\s+|hands-on\s+|real-world\s+|work\s+)?experience\s+(?:with|in|using|of)\b",
    r"\bwithout\s+(?:any\s+)?(?:experience\s+(?:with|in|of)\s+|knowledge\s+of\s+)?\b",
    r"\bnot\s+(?:familiar|proficient|experienced|versed|skilled|comfortable)\s+(?:with|in|at)\b",
    r"\bnever\s+(?:used|worked\s+with|learned|touched|deployed)\b",
    r"\black(?:s|ing)?\s+(?:experience\s+(?:with|in)\s+|knowledge\s+of\s+)?\b",
    r"\bhave\s+not\s+(?:used|worked\s+with|learned|studied)\b",
    r"\bhaven't\s+(?:used|worked\s+with|learned|studied)\b",
    r"\bdo\s+not\s+(?:know|use|have)\b",
    r"\bdon't\s+(?:know|use|have)\b",
    r"\bunfamiliar\s+with\b",
    r"\bno\s+knowledge\s+of\b",
    r"\bno\s+background\s+in\b",
    r"\bno\s+exposure\s+to\b",
    r"\bexcluding\b",
    r"\bexcept\s+(?:for)?\b",
    r"\bno\b",
    r"\bnot\b",
)

CONTRAST_SEPARATORS: Tuple[str, ...] = (
    r"\bbut\b",
    r"\bhowever\b",
    r"\bthough\b",
    r"\balthough\b",
    r"\byet\b",
    r"\binstead\b",
    r"\bwhereas\b",
    r"\bwhile\b",
)

CLAUSE_SPLIT_REGEX = re.compile(r"[.;\n!?]+")
CONTRAST_SPLIT_REGEX = re.compile(
    r"(?:" + "|".join(CONTRAST_SEPARATORS) + r")",
    flags=re.IGNORECASE,
)
NEGATION_REGEX = re.compile(
    r"(?:" + "|".join(NEGATION_PREFIX_PATTERNS) + r")",
    flags=re.IGNORECASE,
)

NON_SKILL_SECTION_HEADERS: Tuple[str, ...] = (
    "interests",
    "hobbies",
    "references",
    "desired skills",
    "learning goals",
    "to learn",
)


@dataclass(frozen=True)
class SkillMatchDetail:
    """Represents a single skill occurrence and its negation classification."""

    skill: str
    clause: str
    is_negated: bool
    reason: str = ""


@dataclass
class NegationFilterReport:
    """Structured report of claimed, negated, and matched skill occurrences."""

    claimed: List[str] = field(default_factory=list)
    negated: List[str] = field(default_factory=list)
    details: List[SkillMatchDetail] = field(default_factory=list)

    def to_dict(self) -> Dict[str, List[str]]:
        """Return a simple dictionary with claimed and negated skill lists."""
        return {
            "claimed": list(self.claimed),
            "negated": list(self.negated),
        }


def _compile_skill_pattern(skill: str) -> re.Pattern[str]:
    """Compile a case-insensitive boundary-aware regex for a skill name."""
    escaped = re.escape(skill.strip())
    return re.compile(rf"(?<![A-Za-z0-9_+#]){escaped}(?![A-Za-z0-9_+#])", re.IGNORECASE)


def _split_into_clauses(text: str) -> List[str]:
    """Split resume text into sentence/line clauses, then contrast sub-clauses."""
    if not text or not text.strip():
        return []
    raw_clauses = [part.strip() for part in CLAUSE_SPLIT_REGEX.split(text) if part.strip()]
    sub_clauses: List[str] = []
    for clause in raw_clauses:
        parts = [p.strip() for p in CONTRAST_SPLIT_REGEX.split(clause) if p.strip()]
        sub_clauses.extend(parts if parts else [clause])
    return sub_clauses


def _is_skill_negated_in_clause(clause: str, skill_match: re.Match[str]) -> Tuple[bool, str]:
    """Determine whether a specific skill match inside a clause is negated."""
    prefix = clause[: skill_match.start()]
    # Check if a negation cue appears in the prefix of the same sub-clause.
    neg_matches = list(NEGATION_REGEX.finditer(prefix))
    if not neg_matches:
        return False, ""

    last_neg = neg_matches[-1]
    between = prefix[last_neg.end() :]
    # If there's a strong positive verb after the negation, don't treat it as negated.
    if re.search(r"\b(?:proficient|experienced|skilled|expert|strong)\s+(?:in|with)\b", between, re.IGNORECASE):
        return False, ""

    return True, last_neg.group(0).strip()


def _is_non_skill_section_line(line: str) -> bool:
    """Return True if a line is a header for a non-claimed section."""
    normalized = line.strip().rstrip(":").lower()
    return normalized in NON_SKILL_SECTION_HEADERS


def analyze_resume_skills_with_negation(
    resume_text: str,
    candidate_skills: Sequence[str],
) -> NegationFilterReport:
    """Analyze candidate skills in resume text and separate claimed vs negated skills.

    If a skill appears both in a negated context and in a separate positive context
    (for example, "No experience with Docker in 2020; later built Docker pipelines"),
    it is treated as claimed.
    """
    if not resume_text or not candidate_skills:
        return NegationFilterReport()

    unique_skills: List[str] = []
    seen_lower = set()
    for skill in candidate_skills:
        cleaned = (skill or "").strip()
        if cleaned and cleaned.lower() not in seen_lower:
            seen_lower.add(cleaned.lower())
            unique_skills.append(cleaned)

    clauses = _split_into_clauses(resume_text)
    claimed_set = set()
    negated_set = set()
    details: List[SkillMatchDetail] = []

    for skill in unique_skills:
        pattern = _compile_skill_pattern(skill)
        found_positive = False
        found_negated = False

        for clause in clauses:
            if _is_non_skill_section_line(clause):
                continue
            for match in pattern.finditer(clause):
                is_neg, reason = _is_skill_negated_in_clause(clause, match)
                details.append(
                    SkillMatchDetail(
                        skill=skill,
                        clause=clause,
                        is_negated=is_neg,
                        reason=reason,
                    )
                )
                if is_neg:
                    found_negated = True
                else:
                    found_positive = True

        if found_positive:
            claimed_set.add(skill)
        elif found_negated:
            negated_set.add(skill)

    claimed = [s for s in unique_skills if s in claimed_set]
    negated = [s for s in unique_skills if s in negated_set]
    return NegationFilterReport(claimed=claimed, negated=negated, details=details)


def extract_claimed_skills_excluding_negations(
    resume_text: str,
    candidate_skills: Iterable[str],
) -> Dict[str, List[str]]:
    """Return a dict with 'claimed' and 'negated' skill lists from resume_text."""
    report = analyze_resume_skills_with_negation(resume_text, list(candidate_skills))
    return report.to_dict()


def filter_negated_skills(
    resume_text: str,
    candidate_skills: Iterable[str],
) -> List[str]:
    """Convenience helper returning only the claimed (non-negated) skills."""
    return extract_claimed_skills_excluding_negations(resume_text, candidate_skills)["claimed"]


def summarize_negation_report(report: NegationFilterReport) -> str:
    """Return a concise human-readable summary of claimed and negated skills."""
    claimed_str = ", ".join(report.claimed) if report.claimed else "none"
    negated_str = ", ".join(report.negated) if report.negated else "none"
    return f"Claimed ({len(report.claimed)}): {claimed_str} | Negated ({len(report.negated)}): {negated_str}"
