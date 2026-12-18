"""Single clear next-step recommendation for the student dashboard."""

from __future__ import annotations

from typing import Any, Dict


def recommend_dashboard_next_step(student_state: Dict[str, Any]) -> Dict[str, str]:
    """Return one prioritized next action based on the student's current progress."""
    state = student_state or {}
    if not state.get("has_resume"):
        return {
            "title": "Upload Your Resume",
            "description": "Start by analyzing your resume to unlock ATS and skill-gap insights.",
            "cta_label": "Analyze Resume",
            "cta_url": "/",
        }
    if not state.get("has_goal"):
        return {
            "title": "Set Your Target Role",
            "description": "Choose a target role and companies to personalize your prep plan.",
            "cta_label": "Set Goal",
            "cta_url": "/goals",
        }
    if not state.get("has_interview_practice"):
        return {
            "title": "Try a Mock Interview",
            "description": "Practice answering role-specific interview questions.",
            "cta_label": "Start Practice",
            "cta_url": "/interview",
        }
    return {
        "title": "Review Pending Applications",
        "description": "Keep your application tracker and upcoming deadlines up to date.",
        "cta_label": "Open Tracker",
        "cta_url": "/applications",
    }
