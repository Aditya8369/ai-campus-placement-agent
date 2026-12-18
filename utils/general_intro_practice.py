"""General (no-company) introduction pitch practice mode.

Allows students to practice a general-role introduction without selecting a
specific company, clearly labeling advice as general rather than company-specific
and ensuring company-specific content is not shown accidentally.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class IntroPracticeContext:
    """Resolved context for an introduction pitch practice session."""

    mode: str  # "general" or "company_specific"
    target_role: str
    target_company: Optional[str]
    advice_scope_label: str
    show_company_tips: bool
    prompts: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize practice context for UI or AI prompt building."""
        return {
            "mode": self.mode,
            "target_role": self.target_role,
            "target_company": self.target_company,
            "advice_scope_label": self.advice_scope_label,
            "show_company_tips": self.show_company_tips,
            "prompts": list(self.prompts),
        }


def build_intro_practice_context(
    target_role: Optional[str] = None,
    target_company: Optional[str] = None,
) -> IntroPracticeContext:
    """Build either a general-role or company-specific introduction context."""
    role = (target_role or "").strip() or "General Placement Role"
    company = (target_company or "").strip() or None

    if company is None:
        return IntroPracticeContext(
            mode="general",
            target_role=role,
            target_company=None,
            advice_scope_label="General Advice (no company selected)",
            show_company_tips=False,
            prompts=[
                f"Introduce your background and strongest skills for {role}.",
                "Highlight one measurable project outcome and what you learned.",
                "End with what kind of team or problem you are excited to work on next.",
            ],
        )

    return IntroPracticeContext(
        mode="company_specific",
        target_role=role,
        target_company=company,
        advice_scope_label=f"Company-Specific Advice for {company}",
        show_company_tips=True,
        prompts=[
            f"Introduce your background tailored to {role} at {company}.",
            f"Connect one project outcome to the kind of engineering work {company} does.",
        ],
    )
