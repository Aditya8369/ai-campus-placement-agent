"""Internship-to-PPO progress checklist helpers."""

from __future__ import annotations

from typing import Dict, Iterable, List

DEFAULT_PPO_ITEMS: List[str] = [
    "Set clear internship goals with mentor",
    "Complete onboarding and local dev setup",
    "Ship first scoped feature or fix",
    "Request mid-internship feedback",
    "Document measurable project impact",
    "Deliver final presentation",
]


def calculate_ppo_progress(completed_items: Iterable[str], total_items: List[str] | None = None) -> Dict[str, object]:
    """Compute checklist completion percentage and remaining milestones."""
    items = list(total_items if total_items is not None else DEFAULT_PPO_ITEMS)
    done = {item.strip() for item in completed_items if item and item.strip()}
    completed = [i for i in items if i in done]
    remaining = [i for i in items if i not in done]
    pct = round((len(completed) / len(items)) * 100, 1) if items else 0.0
    return {"completed_count": len(completed), "total_count": len(items), "percent": pct, "remaining": remaining}
