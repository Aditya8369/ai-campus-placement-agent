"""Configuration-free sample demo provider when live AI services are unavailable.

Ensures the sample demo experience remains usable without API keys or live
AI credentials, while clearly labeling live-only actions as unavailable.
"""

from __future__ import annotations

from typing import Any, Dict


def get_precomputed_sample_demo(ai_available: bool = False) -> Dict[str, Any]:
    """Return precomputed sample demo data independent of external AI credentials."""
    return {
        "is_sample_demo": True,
        "ats_score": 84,
        "target_role": "Software Development Engineer",
        "summary": "Precomputed sample analysis showing strong Python and SQL fundamentals.",
        "strengths": ["Python", "SQL", "REST APIs", "Git"],
        "missing_skills": ["Docker", "System Design"],
        "recommendations": [
            "Add quantified latency or throughput metrics to your backend project bullets.",
            "Include containerization experience with Docker.",
        ],
        "live_ai_available": bool(ai_available),
        "live_actions_notice": (
            ""
            if ai_available
            else "Live AI customization is unavailable without provider credentials; showing precomputed sample data."
        ),
    }
