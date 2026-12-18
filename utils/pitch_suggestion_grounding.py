"""Separates student-provided facts from AI wording suggestions in pitches.

Ensures suggested rewrites are clearly labeled as AI suggestions and flags any
ungrounded skills or claims that did not appear in the student's original input.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List


@dataclass(frozen=True)
class GroundedPitchFeedback:
    """Pitch feedback separating student facts from labeled AI suggestions."""

    student_facts_used: List[str] = field(default_factory=list)
    suggested_wording: str = ""
    suggestion_label: str = "AI Wording Suggestion (verify before using)"
    ungrounded_claims: List[str] = field(default_factory=list)
    has_ungrounded_claims: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Serialize grounded pitch feedback."""
        return {
            "student_facts_used": list(self.student_facts_used),
            "suggested_wording": self.suggested_wording,
            "suggestion_label": self.suggestion_label,
            "ungrounded_claims": list(self.ungrounded_claims),
            "has_ungrounded_claims": self.has_ungrounded_claims,
        }


def check_pitch_suggestions_against_facts(
    student_text: str,
    suggested_wording: str,
    candidate_claims: Iterable[str] = (),
) -> GroundedPitchFeedback:
    """Verify which candidate claims are grounded in student_text vs invented."""
    lowered_student = (student_text or "").lower()
    facts_used: List[str] = []
    ungrounded: List[str] = []

    for claim in candidate_claims:
        cleaned = (claim or "").strip()
        if not cleaned:
            continue
        if cleaned.lower() in lowered_student:
            facts_used.append(cleaned)
        else:
            ungrounded.append(cleaned)

    return GroundedPitchFeedback(
        student_facts_used=facts_used,
        suggested_wording=(suggested_wording or "").strip(),
        ungrounded_claims=ungrounded,
        has_ungrounded_claims=bool(ungrounded),
    )
