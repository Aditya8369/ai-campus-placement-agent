"""Interview difficulty level selector and question-filtering helpers."""

from __future__ import annotations

from typing import Dict, List


DIFFICULTY_LEVELS = ("beginner", "intermediate", "advanced")


def select_interview_difficulty(level: str) -> Dict[str, str]:
    """Validate and return metadata for the chosen interview difficulty."""
    cleaned = (level or "intermediate").strip().lower()
    if cleaned not in DIFFICULTY_LEVELS:
        raise ValueError(f"Unsupported difficulty '{level}'. Choose from: {', '.join(DIFFICULTY_LEVELS)}.")
    descriptions = {
        "beginner": "Core concepts, foundational definitions, and guided follow-ups.",
        "intermediate": "Practical problem-solving, trade-offs, and project deep-dives.",
        "advanced": "System design, edge cases, scaling, and architecture decisions.",
    }
    return {"level": cleaned, "description": descriptions[cleaned]}
