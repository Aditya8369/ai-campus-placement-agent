"""User correction layer for automated job-skill matching.

Allows students to mark an automated skill match as incorrect or confirm a
suggested/missing skill as matched, updating the displayed comparison without
mutating the original resume or job description.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List


@dataclass
class SkillMatchCorrections:
    """Tracks user overrides for automated skill matches."""

    confirmed_matches: List[str] = field(default_factory=list)
    rejected_matches: List[str] = field(default_factory=list)

    def confirm_skill(self, skill: str) -> None:
        """Mark a skill as matched by the student's confirmation."""
        cleaned = (skill or "").strip()
        if not cleaned:
            return
        self.rejected_matches = [s for s in self.rejected_matches if s.lower() != cleaned.lower()]
        if not any(s.lower() == cleaned.lower() for s in self.confirmed_matches):
            self.confirmed_matches.append(cleaned)

    def reject_skill(self, skill: str) -> None:
        """Mark an automated skill match as incorrect."""
        cleaned = (skill or "").strip()
        if not cleaned:
            return
        self.confirmed_matches = [s for s in self.confirmed_matches if s.lower() != cleaned.lower()]
        if not any(s.lower() == cleaned.lower() for s in self.rejected_matches):
            self.rejected_matches.append(cleaned)


def apply_skill_match_corrections(
    matched_skills: Iterable[str],
    missing_skills: Iterable[str],
    corrections: SkillMatchCorrections,
) -> Dict[str, Any]:
    """Return updated matched/missing lists after applying user corrections."""
    rejected_lower = {s.lower() for s in corrections.rejected_matches}
    confirmed_lower = {s.lower() for s in corrections.confirmed_matches}

    updated_matched: List[str] = []
    updated_missing: List[str] = []

    for skill in matched_skills or []:
        if skill.lower() in rejected_lower:
            updated_missing.append(skill)
        else:
            updated_matched.append(skill)

    for skill in missing_skills or []:
        if skill.lower() in confirmed_lower:
            if not any(m.lower() == skill.lower() for m in updated_matched):
                updated_matched.append(skill)
        else:
            updated_missing.append(skill)

    total = len(updated_matched) + len(updated_missing)
    match_pct = round((len(updated_matched) / total) * 100.0, 1) if total else 0.0

    return {
        "matched_skills": updated_matched,
        "missing_skills": updated_missing,
        "match_percentage": match_pct,
        "has_user_corrections": bool(corrections.confirmed_matches or corrections.rejected_matches),
    }
