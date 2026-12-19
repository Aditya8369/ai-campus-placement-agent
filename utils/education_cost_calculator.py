"""Educational cost comparison calculator."""

from __future__ import annotations

from typing import Dict, List


def calculate_option_net_cost(
    tuition: float,
    living: float,
    other: float = 0.0,
    scholarship: float = 0.0,
) -> float:
    """Calculate non-negative net cost for a single educational option."""
    total = float(tuition) + float(living) + float(other) - float(scholarship)
    return round(max(total, 0.0), 2)


def compare_education_options(options: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Return educational options sorted by ascending net cost."""
    scored = []
    for opt in options:
        net = calculate_option_net_cost(
            float(opt.get("tuition", 0)),
            float(opt.get("living", 0)),
            float(opt.get("other", 0)),
            float(opt.get("scholarship", 0)),
        )
        scored.append({"name": str(opt.get("name", "Option")), "net_cost": net})
    return sorted(scored, key=lambda x: x["net_cost"])
