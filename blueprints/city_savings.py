"""
City Cost-of-Living & Monthly Savings Estimator Blueprint (#1949)
=================================================================
Estimates approximate monthly savings across Indian placement cities
from a student's monthly in-hand salary using `data/city_living_costs.json`.
"""

from flask import Blueprint, jsonify, render_template, request

from utils.city_living_costs import (
    CityLivingCostError,
    compare_across_cities,
    estimate_monthly_savings,
    load_city_living_costs,
)

city_savings_bp = Blueprint("city_savings", __name__)


@city_savings_bp.route("/city-savings", methods=["GET"])
def city_savings_page():
    """Render the City Cost-of-Living & Monthly Savings Estimator page."""
    catalog = load_city_living_costs()
    prefill_in_hand = request.args.get("in_hand") or "65000"
    return render_template(
        "city_savings.html",
        catalog=catalog,
        cities=catalog["cities"],
        prefill_in_hand=prefill_in_hand,
    )


@city_savings_bp.route("/api/city-savings/cities", methods=["GET"])
def api_get_city_living_costs():
    """Return all curated Indian cities with approximate costs and last-reviewed date."""
    catalog = load_city_living_costs()
    return jsonify({"success": True, **catalog}), 200


@city_savings_bp.route("/api/city-savings/estimate", methods=["POST"])
def api_estimate_city_savings():
    """Estimate approximate monthly savings for a city and monthly in-hand salary."""
    payload = request.get_json(silent=True) or {}
    city = payload.get("city", "")
    monthly_in_hand = payload.get("monthly_in_hand")
    if monthly_in_hand is None:
        monthly_in_hand = payload.get("monthly_in_hand_inr")

    try:
        estimate = estimate_monthly_savings(monthly_in_hand_inr=monthly_in_hand, city=city)
        comparison = compare_across_cities(monthly_in_hand_inr=monthly_in_hand)
        return jsonify({
            "success": True,
            "estimate": estimate,
            "all_cities": comparison["comparisons"],
        }), 200
    except CityLivingCostError as exc:
        return jsonify({
            "success": False,
            "city_missing": exc.city_missing,
            "error": exc.message,
        }), exc.status_code
