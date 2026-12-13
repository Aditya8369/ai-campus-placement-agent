"""
Role Top Skills Guidance Service (utils/role_top_skills_service.py)
===================================================================
Loads curated most-requested skills per role (with approximate rank and
last-updated date) from data/role_top_skills.json and marks which skills
the student already has.
"""

import datetime
import json
import os
from typing import Any, Dict, Iterable, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ROLE_TOP_SKILLS_PATH = os.path.join(BASE_DIR, "data", "role_top_skills.json")
DEFAULT_DISCLAIMER = (
    "This list is curated guidance based on common entry-level postings and may "
    "be out of date. Always verify requirements against the target job description."
)


def validate_role_top_skills_entries(roles: List[Dict[str, Any]]) -> None:
    """Validate that every role entry has a valid YYYY-MM-DD last_updated date and ranked skills."""
    if not isinstance(roles, list):
        raise ValueError("'roles' must be a list.")

    for idx, role in enumerate(roles):
        role_name = role.get("role_name") or role.get("role_id") or f"role#{idx}"
        last_updated = role.get("last_updated")
        if not last_updated or not isinstance(last_updated, str) or not last_updated.strip():
            raise ValueError(f"Role '{role_name}' is missing required 'last_updated' date.")
        try:
            datetime.date.fromisoformat(last_updated.strip())
        except ValueError as exc:
            raise ValueError(
                f"Role '{role_name}' has invalid 'last_updated' date '{last_updated}' (expected YYYY-MM-DD)."
            ) from exc

        skills = role.get("skills")
        if not isinstance(skills, list) or not skills:
            raise ValueError(f"Role '{role_name}' must list at least one skill.")
        for item in skills:
            if not isinstance(item, dict) or not str(item.get("skill") or "").strip():
                raise ValueError(f"Role '{role_name}' has a skill entry missing 'skill'.")
            if not isinstance(item.get("rank"), int) or item["rank"] < 1:
                raise ValueError(f"Role '{role_name}' has invalid 'rank' for skill '{item.get('skill')}'.")


def load_role_top_skills(data_path: Optional[str] = None) -> Dict[str, Any]:
    """Load and validate curated role top skills from JSON data file."""
    target_path = data_path or DEFAULT_ROLE_TOP_SKILLS_PATH
    with open(target_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    roles = payload.get("roles") or []
    validate_role_top_skills_entries(roles)
    return {
        "guidance_disclaimer": str(payload.get("guidance_disclaimer") or DEFAULT_DISCLAIMER).strip(),
        "roles": roles,
    }


def get_top_skills_for_role(
    role_query: Optional[str] = None,
    student_skills: Optional[Iterable[str]] = None,
    data_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return the selected role's ranked top skills with `already_has` marked
    against `student_skills`, plus `last_updated` and `guidance_disclaimer`.
    """
    loaded = load_role_top_skills(data_path=data_path)
    roles = loaded["roles"]
    if not roles:
        return {
            "guidance_disclaimer": loaded["guidance_disclaimer"],
            "selected_role": None,
            "available_roles": [],
        }

    q = (role_query or "").strip().lower()
    selected = None
    if q:
        for r in roles:
            if r.get("role_id", "").lower() == q or r.get("role_name", "").lower() == q:
                selected = r
                break
        if selected is None:
            for r in roles:
                if q in r.get("role_name", "").lower() or r.get("role_name", "").lower() in q:
                    selected = r
                    break
    if selected is None:
        selected = roles[0]

    student_set = {str(s).strip().lower() for s in (student_skills or []) if str(s).strip()}
    ranked_skills = sorted(selected["skills"], key=lambda x: int(x["rank"]))
    annotated_skills = []
    have_count = 0
    for item in ranked_skills:
        skill_name = str(item["skill"]).strip()
        already_has = skill_name.lower() in student_set
        if already_has:
            have_count += 1
        annotated_skills.append({
            "rank": int(item["rank"]),
            "skill": skill_name,
            "already_has": already_has,
        })

    return {
        "guidance_disclaimer": loaded["guidance_disclaimer"],
        "selected_role": {
            "role_id": selected["role_id"],
            "role_name": selected["role_name"],
            "last_updated": selected["last_updated"],
            "skills": annotated_skills,
            "already_has_count": have_count,
            "total_skills": len(annotated_skills),
        },
        "available_roles": [
            {"role_id": r["role_id"], "role_name": r["role_name"]} for r in roles
        ],
    }
