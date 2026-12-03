"""
Per-Feature Data Usage Controls Subsystem (utils/per_feature_privacy_controls.py)
=================================================================================
Centralized privacy settings allowing students to individually permit or restrict
data category usage (resume text, project details, job application tracking, voice recordings)
across specific platform capabilities (AI recommendations, recruiter matching, mock interviews) (Issue #826).
"""

from typing import Dict, Any, List, Optional

# Default feature permission rules
DEFAULT_FEATURE_CONTROLS = {
    "resume_text": {
        "label": "Resume Content",
        "description": "Used to generate ATS scores and skill gap analyses.",
        "features": {
            "ats_scanner": True,
            "job_matching": True,
            "mock_interviews": True,
            "recruiter_showcase": False,
        },
    },
    "projects": {
        "label": "Projects & GitHub Portfolio",
        "description": "Used for resume bullet extraction and engineering quality scoring.",
        "features": {
            "portfolio_review": True,
            "bullet_generator": True,
            "recruiter_showcase": True,
        },
    },
    "application_history": {
        "label": "Job Application Tracker Records",
        "description": "Used to detect upcoming deadlines and application staleness.",
        "features": {
            "deadline_reminders": True,
            "analytics_dashboard": True,
            "recruiter_sharing": False,
        },
    },
    "voice_recordings": {
        "label": "Voice & Audio Recordings",
        "description": "Audio captured during browser-based mock interviews.",
        "features": {
            "playback_review": True,
            "speech_transcription": True,
            "cloud_backup": False,
        },
    },
}

# In-memory user settings: _USER_PERMISSIONS[student_id] = copy_of_settings
_USER_PERMISSIONS: Dict[str, Dict[str, Any]] = {}


def get_student_feature_controls(student_id: str) -> Dict[str, Any]:
    """
    Retrieves current per-feature data usage controls for a student.
    """
    if student_id not in _USER_PERMISSIONS:
        _USER_PERMISSIONS[student_id] = {k: v.copy() for k, v in DEFAULT_FEATURE_CONTROLS.items()}

    return {
        "success": True,
        "student_id": student_id,
        "controls": _USER_PERMISSIONS[student_id],
    }


def update_student_feature_controls(
    student_id: str,
    data_category: str,
    feature_name: str,
    enabled: bool,
) -> Dict[str, Any]:
    """
    Toggles permission for a specific feature and data category.
    """
    if student_id not in _USER_PERMISSIONS:
        _USER_PERMISSIONS[student_id] = {k: v.copy() for k, v in DEFAULT_FEATURE_CONTROLS.items()}

    cat = data_category.lower().strip()
    if cat not in _USER_PERMISSIONS[student_id]:
        return {"success": False, "error": f"Invalid data category '{data_category}'"}

    feats = _USER_PERMISSIONS[student_id][cat]["features"]
    if feature_name not in feats:
        return {"success": False, "error": f"Invalid feature '{feature_name}' for category '{data_category}'"}

    feats[feature_name] = bool(enabled)

    return {
        "success": True,
        "message": f"Updated '{feature_name}' in category '{cat}' to {enabled}.",
        "updated_controls": _USER_PERMISSIONS[student_id][cat],
    }
