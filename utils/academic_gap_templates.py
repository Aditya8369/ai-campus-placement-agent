"""Templates for explaining academic gaps or backlogs constructively."""

from __future__ import annotations

from typing import Dict, List

TEMPLATES: Dict[str, str] = {
    "health": "I took time off to address a personal health matter, stayed current with core concepts, and returned ready to contribute.",
    "family": "Due to a family responsibility, I paused my studies briefly and have since completed my coursework consistently.",
    "backlog_cleared": "I had a backlog in {subject}, focused on rebuilding my fundamentals, and cleared it with consistent effort.",
    "skill_building": "I used the gap period to strengthen my practical skills in {focus} through projects and self-study.",
}


def list_gap_template_keys() -> List[str]:
    return sorted(TEMPLATES.keys())


def render_gap_template(key: str, *, subject: str = "a core subject", focus: str = "software development") -> str:
    template = TEMPLATES.get((key or "").strip().lower())
    if not template:
        raise ValueError(f"Unknown template key: {key}")
    return template.format(subject=subject, focus=focus)
