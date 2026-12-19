"""Configurable campus offer-eligibility planner."""

from __future__ import annotations

from typing import Dict, List


def check_offer_eligibility(
    current_offers_lpa: List[float],
    target_ctc_lpa: float,
    *,
    max_offers: int = 2,
    upgrade_multiplier: float = 1.5,
) -> Dict[str, object]:
    """Check whether a student is eligible to apply for a target offer."""
    if len(current_offers_lpa) >= max_offers:
        return {"eligible": False, "reason": f"Reached max offer limit ({max_offers})."}
    if not current_offers_lpa:
        return {"eligible": True, "reason": "No existing offers."}
    highest = max(current_offers_lpa)
    required = round(highest * upgrade_multiplier, 2)
    if target_ctc_lpa >= required:
        return {"eligible": True, "reason": f"Meets upgrade threshold (>= {required} LPA)."}
    return {"eligible": False, "reason": f"Below upgrade threshold (requires >= {required} LPA)."}
