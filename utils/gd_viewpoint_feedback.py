"""Viewpoint-neutral group-discussion (GD) evaluation helpers.

Assesses clarity, reasoning, evidence, and engagement without penalizing a
student's reasonable viewpoint simply because it differs from a single expected
stance. Distinguishes factual errors from differences of opinion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


OPINION_DISMISSAL_PHRASES = (
    "your opinion is wrong",
    "you are wrong to think",
    "incorrect viewpoint",
    "wrong stance",
)


@dataclass(frozen=True)
class GDEvaluationResult:
    """Structured group-discussion feedback separating reasoning from stance."""

    clarity_score: int
    reasoning_score: int
    engagement_score: int
    factual_errors: List[str] = field(default_factory=list)
    strengths: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    stance_note: str = "Evaluated on clarity, reasoning, and support rather than viewpoint agreement."

    def to_dict(self) -> Dict[str, Any]:
        """Serialize GD evaluation result."""
        return {
            "clarity_score": self.clarity_score,
            "reasoning_score": self.reasoning_score,
            "engagement_score": self.engagement_score,
            "factual_errors": list(self.factual_errors),
            "strengths": list(self.strengths),
            "suggestions": list(self.suggestions),
            "stance_note": self.stance_note,
        }


def sanitize_opinion_bias_in_feedback(feedback_text: str) -> str:
    """Replace opinion-dismissing phrasing with neutral, reasoning-focused phrasing."""
    cleaned = (feedback_text or "").strip()
    lowered = cleaned.lower()
    for phrase in OPINION_DISMISSAL_PHRASES:
        if phrase in lowered:
            return (
                "Consider supporting this viewpoint with concrete examples or trade-offs "
                "so listeners can follow your reasoning."
            )
    return cleaned


def evaluate_gd_response_neutrally(
    response_text: str,
    factual_errors: Optional[List[str]] = None,
) -> GDEvaluationResult:
    """Evaluate a GD contribution on clarity, reasoning, and engagement."""
    text = (response_text or "").strip()
    words = text.split()
    word_count = len(words)

    has_reasoning_cue = any(
        cue in text.lower()
        for cue in ("because", "therefore", "for example", "however", "on the other hand", "trade-off")
    )
    clarity = 8 if word_count >= 20 else 5
    reasoning = 8 if has_reasoning_cue else 5
    engagement = 7 if word_count >= 15 else 4

    strengths = []
    suggestions = []
    if has_reasoning_cue:
        strengths.append("Supports the viewpoint with explicit reasoning or examples.")
    else:
        suggestions.append("Add a concrete example or 'because' clause to strengthen your argument.")

    if word_count < 20:
        suggestions.append("Expand slightly to state both your main point and a supporting reason.")
    else:
        strengths.append("Clear and well-paced contribution length.")

    return GDEvaluationResult(
        clarity_score=clarity,
        reasoning_score=reasoning,
        engagement_score=engagement,
        factual_errors=list(factual_errors or []),
        strengths=strengths,
        suggestions=suggestions,
    )
