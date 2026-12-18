"""Role-specific mock interview question bank and session builder."""

from __future__ import annotations

from typing import Dict, List


ROLE_INTERVIEW_TOPICS: Dict[str, List[str]] = {
    "backend": ["REST API design", "Database indexing & transactions", "Caching & concurrency"],
    "frontend": ["DOM & rendering performance", "State management", "Accessibility & ARIA"],
    "data": ["SQL window functions", "Data cleaning & pipelines", "Experimentation & metrics"],
    "sde": ["Data structures & algorithms", "System design basics", "Testing & debugging"],
}


def get_role_interview_questions(role: str) -> List[str]:
    """Return tailored mock interview prompts for the selected role."""
    lowered = (role or "").lower()
    for key, topics in ROLE_INTERVIEW_TOPICS.items():
        if key in lowered:
            return [f"Explain your approach to {t} for a {role} role." for t in topics]
    return [f"Explain your approach to {t} for a {role or 'Software'} role." for t in ROLE_INTERVIEW_TOPICS["sde"]]
