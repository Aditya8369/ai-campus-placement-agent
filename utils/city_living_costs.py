"""
City Cost-of-Living & Monthly Savings Estimator (#1949)
=======================================================
Loads curated approximate monthly rent and living costs from
`data/city_living_costs.json` (extensible without code changes) and
estimates approximate monthly savings from a student's monthly in-hand salary.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "city_living_costs.json"


class CityLivingCostError(Exception):
    """Raised on missing city data, invalid salary inputs, or malformed dataset."""

    def __init__(self, message: str, status_code: int = 400, city_missing: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.city_missing = city_missing


def _compute_city_total_cost(city_entry: Dict[str, Any]) -> int:
    return (
        int(city_entry.get("estimated_rent_inr") or 0)
        + int(city_entry.get("food_and_groceries_inr") or 0)
        + int(city_entry.get("commute_and_utilities_inr") or 0)
        + int(city_entry.get("miscellaneous_inr") or 0)
    )


def load_city_living_costs(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load curated Indian city rent and living cost estimates from JSON."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.exists():
        raise CityLivingCostError(f"City cost data file not found: {target}", status_code=500)

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CityLivingCostError(f"Invalid city living cost JSON: {exc}", status_code=500) from exc

    cities = raw.get("cities") if isinstance(raw, dict) else None
    if not isinstance(cities, list) or not cities:
        raise CityLivingCostError("City living cost data must define a non-empty 'cities' list.", status_code=500)

    enriched_cities: List[Dict[str, Any]] = []
    for c in cities:
        if not isinstance(c, dict) or not c.get("id") or not c.get("name"):
            raise CityLivingCostError("Each city entry must include 'id' and 'name'.", status_code=500)
        item = copy.deepcopy(c)
        item["estimated_total_monthly_cost_inr"] = _compute_city_total_cost(item)
        item["is_approximate"] = True
        enriched_cities.append(item)

    return {
        "version": str(raw.get("version") or "1.0"),
        "currency": str(raw.get("currency") or "INR"),
        "last_reviewed": str(raw.get("last_reviewed") or ""),
        "approximate_notice": str(
            raw.get("approximate_notice")
            or "All figures are approximate estimates only."
        ),
        "cities": enriched_cities,
    }


def list_cities(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return enriched city entries from the curated data file."""
    return load_city_living_costs(data_path=data_path)["cities"]


def get_city_cost_profile(
    city_query: str,
    data_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Look up a city by id, canonical name, or alias (case-insensitive)."""
    clean = str(city_query or "").strip().lower()
    if not clean:
        return None

    for city in list_cities(data_path=data_path):
        if str(city["id"]).strip().lower() == clean:
            return city
        if str(city["name"]).strip().lower() == clean:
            return city
        aliases = [str(a).strip().lower() for a in (city.get("aliases") or [])]
        if clean in aliases:
            return city
    return None


def _parse_monthly_in_hand(raw_val: Any) -> float:
    if raw_val is None or isinstance(raw_val, bool):
        raise CityLivingCostError("Monthly in-hand salary must be a positive number.", status_code=400)
    try:
        val = float(str(raw_val).replace(",", "").strip())
    except (ValueError, TypeError) as exc:
        raise CityLivingCostError("Monthly in-hand salary must be numeric.", status_code=400) from exc
    if val <= 0:
        raise CityLivingCostError("Monthly in-hand salary must be greater than zero.", status_code=400)
    return round(val, 2)


def estimate_monthly_savings(
    monthly_in_hand_inr: Any,
    city: str,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Estimate approximate monthly savings from `monthly_in_hand_inr` and `city`.
    Raises `CityLivingCostError(status_code=404, city_missing=True)` when `city`
    is not found in the curated data file.
    """
    in_hand = _parse_monthly_in_hand(monthly_in_hand_inr)
    catalog = load_city_living_costs(data_path=data_path)

    clean_city = str(city or "").strip()
    if not clean_city:
        raise CityLivingCostError(
            "Please select a city to estimate approximate monthly living costs.",
            status_code=400,
        )

    profile = get_city_cost_profile(clean_city, data_path=data_path)
    if profile is None:
        available_names = ", ".join(c["name"] for c in catalog["cities"])
        raise CityLivingCostError(
            f"Cost-of-living data is not currently available for '{clean_city}'. "
            f"Available cities: {available_names}.",
            status_code=404,
            city_missing=True,
        )

    total_cost = int(profile["estimated_total_monthly_cost_inr"])
    monthly_savings = round(in_hand - total_cost, 2)
    annual_savings = round(monthly_savings * 12, 2)
    savings_rate = round((monthly_savings / in_hand) * 100, 1)

    return {
        "city_id": profile["id"],
        "city_name": profile["name"],
        "state": profile.get("state", ""),
        "currency": catalog["currency"],
        "monthly_in_hand_inr": in_hand,
        "estimated_rent_inr": int(profile.get("estimated_rent_inr") or 0),
        "food_and_groceries_inr": int(profile.get("food_and_groceries_inr") or 0),
        "commute_and_utilities_inr": int(profile.get("commute_and_utilities_inr") or 0),
        "miscellaneous_inr": int(profile.get("miscellaneous_inr") or 0),
        "estimated_monthly_cost_inr": total_cost,
        "estimated_monthly_savings_inr": monthly_savings,
        "estimated_annual_savings_inr": annual_savings,
        "savings_rate_pct": savings_rate,
        "is_deficit": monthly_savings < 0,
        "is_approximate": True,
        "approximate_label": "Approximate Estimate Only",
        "approximate_notice": catalog["approximate_notice"],
        "last_reviewed": catalog["last_reviewed"],
        "city_notes": profile.get("notes", ""),
    }


def compare_across_cities(
    monthly_in_hand_inr: Any,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Compare approximate monthly savings for the given salary across all curated cities."""
    in_hand = _parse_monthly_in_hand(monthly_in_hand_inr)
    catalog = load_city_living_costs(data_path=data_path)
    rows: List[Dict[str, Any]] = []
    for city in catalog["cities"]:
        est = estimate_monthly_savings(in_hand, city["id"], data_path=data_path)
        rows.append(est)
    rows.sort(key=lambda r: r["estimated_monthly_savings_inr"], reverse=True)
    return {
        "monthly_in_hand_inr": in_hand,
        "last_reviewed": catalog["last_reviewed"],
        "approximate_notice": catalog["approximate_notice"],
        "is_approximate": True,
        "comparisons": rows,
    }
