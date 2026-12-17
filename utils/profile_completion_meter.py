"""Profile completion progress calculation for student onboarding."""

from __future__ import annotations

from typing import Any, Dict, List


PROFILE_FIELDS = ("name", "email", "graduation_year", "target_role", "resume_uploaded", "skills")


def compute_profile_completion(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Compute completion percentage and list remaining profile fields."""
    data = profile or {}
    completed: List[str] = []
    missing: List[str] = []
    for field_name in PROFILE_FIELDS:
        val = data.get(field_name)
        if bool(val):
            completed.append(field_name)
        else:
            missing.append(field_name)
    pct = int(round((len(completed) / len(PROFILE_FIELDS)) * 100))
    return {
        "percentage": pct,
        "completed_fields": completed,
        "missing_fields": missing,
        "is_complete": not missing,
    }
