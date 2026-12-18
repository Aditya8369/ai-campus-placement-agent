"""User privacy settings management for resumes, analytics, and AI history."""

from __future__ import annotations

from typing import Dict


DEFAULT_PRIVACY_SETTINGS: Dict[str, bool] = {
    "save_resume_text": True,
    "save_ai_history": True,
    "allow_anonymized_analytics": False,
    "share_with_coordinators": False,
}


def update_privacy_settings(
    current: Dict[str, bool],
    updates: Dict[str, object],
) -> Dict[str, bool]:
    """Return updated privacy settings restricted to documented boolean keys."""
    merged = dict(DEFAULT_PRIVACY_SETTINGS)
    if current:
        for k in DEFAULT_PRIVACY_SETTINGS:
            if k in current:
                merged[k] = bool(current[k])
    for k, v in (updates or {}).items():
        if k in DEFAULT_PRIVACY_SETTINGS:
            merged[k] = bool(v)
    return merged
