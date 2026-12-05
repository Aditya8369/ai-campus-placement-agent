"""Role-aware skill confidence planning helpers."""
import json
import os
import re
import unicodedata
from typing import Any, Dict, Iterable, List


ROLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "roles")


def skill_key(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", value).strip("_")[:80]


def _skill_names(value: Any) -> Iterable[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        name = value.get("skill") or value.get("name") or value.get("skill_name")
        return [str(name)] if name else []
    if isinstance(value, list):
        names = []
        for item in value:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, dict):
                name = item.get("skill") or item.get("name") or item.get("skill_name")
                if name:
                    names.append(str(name))
        return names
    return []


def detected_skills(results: Dict[str, Any]) -> List[str]:
    names = []
    resume = results.get("resume_analysis") or results.get("skills_analysis") or {}
    if isinstance(resume, dict):
        names.extend(_skill_names(resume.get("skills") or resume.get("detected_skills") or []))
    job_match = results.get("job_match") or results.get("job_compatibility") or {}
    if isinstance(job_match, dict):
        names.extend(_skill_names(job_match.get("matched_skills") or job_match.get("matching_skills") or []))
    # Some analysis providers store the extracted skill list at the result root.
    names.extend(_skill_names(results.get("detected_skills") or []))
    unique = {}
    for name in names:
        clean = str(name).strip()
        key = skill_key(clean)
        if clean and key:
            unique.setdefault(key, clean)
    return list(unique.values())


def role_importance(target_role: str) -> Dict[str, int]:
    role_name = re.sub(r"[^a-z0-9]+", " ", (target_role or "").lower()).strip()
    try:
        filenames = os.listdir(ROLES_DIR)
    except OSError:
        return {}
    for filename in filenames:
        if not filename.endswith(".json"):
            continue
        try:
            with open(os.path.join(ROLES_DIR, filename), encoding="utf-8") as source:
                role = json.load(source)
        except (OSError, ValueError):
            continue
        aliases = [role.get("name", ""), role.get("id", ""), os.path.splitext(filename)[0]]
        if role_name and any(role_name == re.sub(r"[^a-z0-9]+", " ", alias.lower()).strip() for alias in aliases if alias):
            importance = {skill_key(skill): 3 for skill in role.get("required_skills", [])}
            importance.update({skill_key(skill): 2 for skill in role.get("nice_to_have_skills", [])})
            return importance
    return {}


def practice_link(skill: str) -> Dict[str, str]:
    lowered = skill.lower()
    if any(word in lowered for word in ("sql", "database", "dbms")):
        return {"label": "Practice SQL", "url": "/sql-sandbox"}
    if any(word in lowered for word in ("aptitude", "quantitative", "reasoning")):
        return {"label": "Practice aptitude", "url": "/aptitude"}
    if any(word in lowered for word in ("data structure", "algorithm", "dsa", "coding", "python", "java", "programming")):
        return {"label": "Practice coding", "url": "/coding-practice"}
    if any(word in lowered for word in ("communication", "behavior", "behaviour", " hr", "teamwork")):
        return {"label": "Practice interview", "url": "/interview/readiness-check"}
    from urllib.parse import quote
    return {"label": "Find practice", "url": "/search?q=" + quote(skill)}


def build_skill_plan(results: Dict[str, Any], target_role: str, ratings: Dict[str, int]) -> List[Dict[str, Any]]:
    importance = role_importance(target_role)
    plan = []
    for name in detected_skills(results):
        key = skill_key(name)
        rating = ratings.get(key)
        weight = importance.get(key, 1)
        # Unrated skills are surfaced with the same urgency as a low self-rating.
        priority = weight * (6 - (rating if rating is not None else 1))
        plan.append({
            "key": key,
            "name": name,
            "rating": rating,
            "importance": weight,
            "priority": priority,
            "importance_label": {3: "High", 2: "Medium", 1: "General"}.get(weight, "General"),
            "practice": practice_link(name),
        })
    plan.sort(key=lambda item: (-item["priority"], item["name"].casefold()))
    return plan


def validate_ratings(ratings: Any) -> Dict[str, int]:
    if not isinstance(ratings, dict) or len(ratings) > 100:
        raise ValueError("Ratings must be a JSON object with no more than 100 skills.")
    validated = {}
    for key, rating in ratings.items():
        clean_key = skill_key(key)
        if not clean_key or isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
            raise ValueError("Each skill rating must be a whole number from 1 to 5.")
        validated[clean_key] = rating
    return validated
