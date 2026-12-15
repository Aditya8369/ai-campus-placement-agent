"""Case-insensitive skill normalization and deduplication utilities.

Prevents duplicate skill entries caused by capitalization differences
(e.g., "JavaScript" vs "javascript", "SQL" vs "sql") while preserving
canonical or user-facing spelling.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


CANONICAL_SKILL_SPELLING: Dict[str, str] = {
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "python": "Python",
    "java": "Java",
    "c++": "C++",
    "c#": "C#",
    "sql": "SQL",
    "nosql": "NoSQL",
    "postgresql": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "graphql": "GraphQL",
    "html": "HTML",
    "css": "CSS",
    "aws": "AWS",
    "gcp": "GCP",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "react": "React",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "fastapi": "FastAPI",
    "flask": "Flask",
    "django": "Django",
    "git": "Git",
    "github": "GitHub",
    "ci/cd": "CI/CD",
    "rest api": "REST API",
}

WHITESPACE_REGEX = re.compile(r"\s+")


@dataclass(frozen=True)
class SkillComparisonResult:
    """Result of comparing candidate resume skills against required role skills."""

    matched: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    extra: List[str] = field(default_factory=list)
    match_percentage: float = 0.0

    def to_dict(self) -> Dict[str, object]:
        """Serialize comparison result to a plain dictionary."""
        return {
            "matched": list(self.matched),
            "missing": list(self.missing),
            "extra": list(self.extra),
            "match_percentage": self.match_percentage,
        }


def normalize_skill_key(skill: str) -> str:
    """Return a normalized lowercase comparison key for a skill string."""
    if not skill:
        return ""
    cleaned = WHITESPACE_REGEX.sub(" ", skill.strip()).lower()
    if cleaned == "nodejs":
        return "node.js"
    return cleaned


def choose_preferred_spelling(existing: str, candidate: str) -> str:
    """Pick the best user-facing spelling between two equivalent skill strings.

    Preference order:
    1. Known canonical spelling (e.g., "JavaScript", "SQL", "Node.js").
    2. Mixed-case or uppercase spelling over all-lowercase.
    3. Existing spelling if both have similar casing.
    """
    key = normalize_skill_key(existing)
    if key in CANONICAL_SKILL_SPELLING:
        return CANONICAL_SKILL_SPELLING[key]

    existing_clean = WHITESPACE_REGEX.sub(" ", existing.strip())
    candidate_clean = WHITESPACE_REGEX.sub(" ", candidate.strip())

    existing_has_upper = any(ch.isupper() for ch in existing_clean)
    candidate_has_upper = any(ch.isupper() for ch in candidate_clean)

    if candidate_has_upper and not existing_has_upper:
        return candidate_clean
    return existing_clean


def deduplicate_skills_case_insensitive(
    skills: Iterable[str],
    use_canonical_casing: bool = True,
) -> List[str]:
    """Deduplicate skills ignoring case while preserving user-facing spelling."""
    ordered_keys: List[str] = []
    key_to_display: Dict[str, str] = {}

    for raw in skills or []:
        if not raw or not str(raw).strip():
            continue
        cleaned = WHITESPACE_REGEX.sub(" ", str(raw).strip())
        key = normalize_skill_key(cleaned)
        if not key:
            continue

        if key not in key_to_display:
            ordered_keys.append(key)
            if use_canonical_casing and key in CANONICAL_SKILL_SPELLING:
                key_to_display[key] = CANONICAL_SKILL_SPELLING[key]
            else:
                key_to_display[key] = cleaned
        else:
            if use_canonical_casing:
                key_to_display[key] = choose_preferred_spelling(key_to_display[key], cleaned)

    return [key_to_display[k] for k in ordered_keys]


def merge_skill_lists_case_insensitive(
    primary_skills: Iterable[str],
    secondary_skills: Iterable[str],
    use_canonical_casing: bool = True,
) -> List[str]:
    """Merge two skill collections without creating case-variant duplicates."""
    combined = list(primary_skills or []) + list(secondary_skills or [])
    return deduplicate_skills_case_insensitive(combined, use_canonical_casing=use_canonical_casing)


def compare_skills_case_insensitive(
    resume_skills: Sequence[str],
    required_skills: Sequence[str],
    use_canonical_casing: bool = True,
) -> SkillComparisonResult:
    """Compare resume skills against required skills using case-insensitive keys.

    Preserves user-facing spelling for matched, missing, and extra skills.
    """
    dedup_resume = deduplicate_skills_case_insensitive(
        resume_skills, use_canonical_casing=use_canonical_casing
    )
    dedup_required = deduplicate_skills_case_insensitive(
        required_skills, use_canonical_casing=use_canonical_casing
    )

    resume_map: Dict[str, str] = {normalize_skill_key(s): s for s in dedup_resume}
    required_map: Dict[str, str] = {normalize_skill_key(s): s for s in dedup_required}

    matched: List[str] = []
    missing: List[str] = []
    for req_key, req_display in required_map.items():
        if req_key in resume_map:
            matched.append(resume_map[req_key])
        else:
            missing.append(req_display)

    extra: List[str] = [
        res_display
        for res_key, res_display in resume_map.items()
        if res_key not in required_map
    ]

    total_required = len(required_map)
    match_pct = round((len(matched) / total_required) * 100.0, 2) if total_required > 0 else 0.0

    return SkillComparisonResult(
        matched=matched,
        missing=missing,
        extra=extra,
        match_percentage=match_pct,
    )


def count_skill_frequencies_case_insensitive(skills: Iterable[str]) -> Dict[str, int]:
    """Count occurrences of each skill while merging capitalization variants."""
    counts: Dict[str, int] = {}
    display_names: Dict[str, str] = {}

    for raw in skills or []:
        if not raw or not str(raw).strip():
            continue
        cleaned = WHITESPACE_REGEX.sub(" ", str(raw).strip())
        key = normalize_skill_key(cleaned)
        if not key:
            continue
        if key not in display_names:
            display_names[key] = CANONICAL_SKILL_SPELLING.get(key, cleaned)
            counts[key] = 0
        counts[key] += 1

    return {display_names[k]: count for k, count in counts.items()}


def find_case_duplicates(skills: Iterable[str]) -> Dict[str, List[str]]:
    """Identify skills that appear with multiple capitalization variants."""
    variants_by_key: Dict[str, List[str]] = {}
    for raw in skills or []:
        if not raw or not str(raw).strip():
            continue
        cleaned = WHITESPACE_REGEX.sub(" ", str(raw).strip())
        key = normalize_skill_key(cleaned)
        if not key:
            continue
        bucket = variants_by_key.setdefault(key, [])
        if cleaned not in bucket:
            bucket.append(cleaned)

    return {
        CANONICAL_SKILL_SPELLING.get(k, variants[0]): variants
        for k, variants in variants_by_key.items()
        if len(variants) > 1
    }


def normalize_skill_groups(
    grouped_skills: Dict[str, Iterable[str]],
    use_canonical_casing: bool = True,
) -> Dict[str, List[str]]:
    """Deduplicate skills within each category and across categories."""
    seen_global = set()
    normalized: Dict[str, List[str]] = {}

    for category, items in (grouped_skills or {}).items():
        deduped = deduplicate_skills_case_insensitive(
            items, use_canonical_casing=use_canonical_casing
        )
        category_list: List[str] = []
        for skill in deduped:
            key = normalize_skill_key(skill)
            if key not in seen_global:
                seen_global.add(key)
                category_list.append(skill)
        normalized[category] = category_list

    return normalized
