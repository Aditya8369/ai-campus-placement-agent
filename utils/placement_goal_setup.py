"""Placement goal setup validation and persistence helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class PlacementGoalConfig:
    """Validated placement goal configuration for a student."""

    target_role: str
    target_companies: List[str] = field(default_factory=list)
    graduation_year: int = 2026
    weekly_hours: int = 10

    def to_dict(self) -> Dict[str, Any]:
        """Serialize goal configuration."""
        return {
            "target_role": self.target_role,
            "target_companies": list(self.target_companies),
            "graduation_year": self.graduation_year,
            "weekly_hours": self.weekly_hours,
        }


def build_placement_goal(
    target_role: str,
    target_companies: List[str],
    graduation_year: int,
    weekly_hours: int,
) -> PlacementGoalConfig:
    """Validate and construct a PlacementGoalConfig."""
    role = (target_role or "").strip()
    if not role:
        raise ValueError("target_role is required.")
    hours = max(1, min(60, int(weekly_hours)))
    companies = [c.strip() for c in (target_companies or []) if c and c.strip()]
    return PlacementGoalConfig(
        target_role=role,
        target_companies=companies,
        graduation_year=int(graduation_year),
        weekly_hours=hours,
    )
