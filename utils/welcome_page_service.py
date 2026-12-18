"""Welcome-page context and first-time student onboarding helpers."""

from __future__ import annotations

from typing import Any, Dict, List


def build_welcome_page_context(student_name: str = "") -> Dict[str, Any]:
    """Return structured welcome-page data for newly registered students."""
    display_name = (student_name or "").strip() or "there"
    steps: List[Dict[str, str]] = [
        {"title": "Upload Your Resume", "description": "Get an instant ATS & skill-gap check.", "url": "/"},
        {"title": "Set Placement Goals", "description": "Choose your target role and companies.", "url": "/goals"},
        {"title": "Practice Interviews", "description": "Try mock interviews and coding drills.", "url": "/interview"},
    ]
    return {
        "greeting": f"Welcome, {display_name}!",
        "subtitle": "Let's get your campus placement preparation started in 3 simple steps.",
        "steps": steps,
        "primary_cta": {"label": "Analyze My Resume", "url": "/"},
        "skip_url": "/dashboard",
    }
