"""Role-aware resume skills reorganizer with plain-text output."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union


ROLE_TEMPLATES_PATH = Path(__file__).resolve().parent.parent / "data" / "role_templates.json"

CATEGORY_ORDER: Tuple[str, ...] = ("Languages", "Frameworks", "Databases", "Tools", "Other")

CATEGORY_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "Languages": (
        "python", "java", "javascript", "typescript", "c", "c++", "c#", "go", "golang",
        "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "html", "css", "bash", "shell",
    ),
    "Frameworks": (
        "react", "next.js", "nextjs", "vue", "angular", "svelte", "node.js", "nodejs", "express",
        "flask", "django", "fastapi", "spring", "spring boot", "tailwind css", "tailwindcss",
        "bootstrap", "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "langchain",
        "redux", "graphql", "rest apis", "rest api", "selenium", "cypress", "playwright",
    ),
    "Databases": (
        "sql", "postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis", "firebase",
        "oracle", "dynamodb", "cassandra", "elasticsearch", "relational databases",
    ),
    "Tools": (
        "git", "github", "gitlab", "docker", "kubernetes", "linux", "aws", "google cloud", "gcp",
        "azure", "ci/cd", "jenkins", "terraform", "ansible", "postman", "vs code", "intellij idea",
        "webpack", "vite", "chrome devtools", "figma", "jira", "tableau", "power bi", "excel",
    ),
}

ROLE_CATEGORY_PRIORITY: Dict[str, Tuple[str, ...]] = {
    "backend_developer": ("Databases", "Languages", "Frameworks", "Tools", "Other"),
    "frontend_developer": ("Frameworks", "Languages", "Tools", "Databases", "Other"),
    "full_stack_developer": ("Frameworks", "Languages", "Databases", "Tools", "Other"),
    "devops_engineer": ("Tools", "Languages", "Databases", "Frameworks", "Other"),
    "cloud_engineer": ("Tools", "Languages", "Databases", "Frameworks", "Other"),
    "data_analyst": ("Databases", "Languages", "Tools", "Frameworks", "Other"),
    "data_scientist": ("Languages", "Frameworks", "Databases", "Tools", "Other"),
    "software_developer": ("Languages", "Frameworks", "Databases", "Tools", "Other"),
}


def _load_role_profiles() -> List[Dict[str, Any]]:
    if not ROLE_TEMPLATES_PATH.is_file():
        return []
    try:
        data = json.loads(ROLE_TEMPLATES_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _find_role_profile(target_role: Optional[str]) -> Optional[Dict[str, Any]]:
    if not target_role or not target_role.strip():
        return None
    norm = target_role.strip().lower()
    for profile in _load_role_profiles():
        if (
            str(profile.get("id", "")).strip().lower() == norm
            or str(profile.get("name", "")).strip().lower() == norm
        ):
            return profile
    return None


def parse_skills_input(skills_input: Union[str, Sequence[str]]) -> List[str]:
    """
    Parse a comma/newline/bullet-separated string or list into deduplicated skills
    preserving original spelling.
    """
    if isinstance(skills_input, (list, tuple, set)):
        raw_items = [str(s).strip() for s in skills_input]
    elif isinstance(skills_input, str):
        cleaned = re.sub(r"^(?:skills|technical\s+skills)\s*:\s*", "", skills_input.strip(), flags=re.IGNORECASE)
        raw_items = [part.strip(" \t\r\n-*•–") for part in re.split(r"[,;\n|]+", cleaned)]
    else:
        raw_items = []

    deduped: List[str] = []
    seen = set()
    for item in raw_items:
        if not item:
            continue
        key = item.lower()
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped


def categorize_skill(skill: str) -> str:
    """Assign a single skill to Languages, Frameworks, Databases, Tools, or Other."""
    norm = skill.strip().lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if norm in keywords:
            return category
    return "Other"


def _skill_relevance_score(skill: str, role_profile: Optional[Dict[str, Any]]) -> int:
    if not role_profile:
        return 0
    norm = skill.strip().lower()
    core = {str(s).strip().lower() for s in role_profile.get("core_skills", [])}
    good = {str(s).strip().lower() for s in role_profile.get("good_to_have_skills", [])}
    tools = {str(s).strip().lower() for s in role_profile.get("typical_tools", [])}

    if norm in core:
        return 3
    if norm in good:
        return 2
    if norm in tools:
        return 1
    return 0


def reorganize_skills(
    skills_input: Union[str, Sequence[str]],
    target_role: str = "software_developer",
) -> Dict[str, Any]:
    """
    Group existing skills into categories (Languages, Frameworks, Databases, Tools, Other),
    order categories and skills by relevance to ``target_role``, and return plain-text output.

    Guarantees that no new skills are added and the set of skills before and after is identical.
    """
    original_skills = parse_skills_input(skills_input)
    role_profile = _find_role_profile(target_role)
    role_id = (role_profile or {}).get("id") or (target_role or "software_developer").strip().lower()
    role_name = (role_profile or {}).get("name") or target_role or "Software Developer"

    grouped: Dict[str, List[Tuple[int, int, str]]] = {cat: [] for cat in CATEGORY_ORDER}
    for idx, skill in enumerate(original_skills):
        cat = categorize_skill(skill)
        rel = _skill_relevance_score(skill, role_profile)
        grouped[cat].append((rel, idx, skill))

    priority_tuple = ROLE_CATEGORY_PRIORITY.get(role_id, CATEGORY_ORDER)
    priority_index = {cat: pos for pos, cat in enumerate(priority_tuple)}

    ordered_categories: List[Dict[str, Any]] = []
    category_sort_items: List[Tuple[Tuple[int, int, int, int], str, List[str]]] = []

    for cat in CATEGORY_ORDER:
        entries = grouped[cat]
        if not entries:
            continue
        # Sort skills within category by relevance descending, then original order
        entries.sort(key=lambda item: (-item[0], item[1]))
        sorted_skills = [item[2] for item in entries]
        max_rel = max(item[0] for item in entries)
        total_rel = sum(item[0] for item in entries)
        # Keep 'Other' after matched technical categories unless it is the only one
        is_other = 1 if cat == "Other" else 0
        sort_key = (is_other, priority_index.get(cat, 99), -max_rel, -total_rel)
        category_sort_items.append((sort_key, cat, sorted_skills))

    category_sort_items.sort(key=lambda item: item[0])

    plain_lines: List[str] = []
    reorganized_flat: List[str] = []
    for _, cat, skills_list in category_sort_items:
        ordered_categories.append({"category": cat, "skills": skills_list})
        plain_lines.append(f"{cat}: {', '.join(skills_list)}")
        reorganized_flat.extend(skills_list)

    return {
        "target_role_id": role_id,
        "target_role": role_name,
        "original_skills": original_skills,
        "reorganized_skills": reorganized_flat,
        "categories": ordered_categories,
        "plain_text": "\n".join(plain_lines),
    }
