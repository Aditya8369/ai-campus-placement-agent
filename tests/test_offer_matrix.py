import json

import pytest
from flask import Flask

from blueprints.offer_matrix import offer_matrix_bp
from utils.offer_decision_engine import (
    OfferDecisionError,
    evaluate_offer_matrix,
    export_offer_matrix,
)


@pytest.fixture
def standalone_offer_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(offer_matrix_bp)
    return test_app


def test_weighted_scoring_and_ranking_calculation():
    evaluation = evaluate_offer_matrix(
        {
            "weights": {
                "role_alignment": 5,
                "tech_stack_growth": 5,
                "compensation_stability": 2,
                "location_cost": 2,
                "mentorship_culture": 3,
                "ppo_brand_value": 3,
            },
            "offers": [
                {
                    "company": "Product Co",
                    "role": "Backend SDE",
                    "scores": {
                        "role_alignment": 9,
                        "tech_stack_growth": 9,
                        "compensation_stability": 7,
                        "location_cost": 7,
                        "mentorship_culture": 8,
                        "ppo_brand_value": 8,
                    },
                },
                {
                    "company": "Services Co",
                    "role": "Analyst",
                    "scores": {
                        "role_alignment": 5,
                        "tech_stack_growth": 5,
                        "compensation_stability": 9,
                        "location_cost": 9,
                        "mentorship_culture": 6,
                        "ppo_brand_value": 6,
                    },
                },
            ],
        }
    )

    assert evaluation["total_weight_units"] == 20
    assert evaluation["winner_companies"] == ["Product Co"]
    assert evaluation["ranked_offers"][0]["company"] == "Product Co"
    # (9*5 + 9*5 + 7*2 + 7*2 + 8*3 + 8*3) / 200 * 100 = 166 / 200 * 100 = 83.0
    assert evaluation["ranked_offers"][0]["normalized_total"] == 83.0
    assert evaluation["ranked_offers"][1]["normalized_total"] == 61.0


def test_export_offer_matrix_markdown_and_json():
    evaluation = evaluate_offer_matrix(
        {
            "offers": [
                {"company": "Google", "role": "SDE-1", "scores": {"role_alignment": 9}},
                {"company": "Microsoft", "role": "SDE-1", "scores": {"role_alignment": 8}},
            ]
        }
    )

    md_text, md_mime, md_name = export_offer_matrix(evaluation, export_format="markdown")
    assert "text/markdown" in md_mime
    assert md_name == "offer_decision_matrix.md"
    assert "| Google (SDE-1) | Microsoft (SDE-1) |" in md_text
    assert "**Normalized Weighted Total**" in md_text

    json_text, json_mime, json_name = export_offer_matrix(evaluation, export_format="json")
    assert "application/json" in json_mime
    assert json_name == "offer_decision_matrix.json"
    parsed = json.loads(json_text)
    assert parsed["schema"] == "campus-offer-decision-matrix-v1"
    assert parsed["offer_count"] == 2


def test_enforces_max_4_offers_and_valid_weight_ranges():
    five_offers = [{"company": f"Comp {i}", "role": "SDE"} for i in range(5)]
    with pytest.raises(OfferDecisionError, match="at most 4 offers"):
        evaluate_offer_matrix({"offers": five_offers})

    with pytest.raises(OfferDecisionError, match="between 1 and 5"):
        evaluate_offer_matrix(
            {
                "weights": {"role_alignment": 7},
                "offers": [{"company": "Google", "role": "SDE"}],
            }
        )


def test_offer_matrix_blueprint_routes(standalone_offer_app):
    client = standalone_offer_app.test_client()

    page = client.get("/offer-matrix")
    assert page.status_code == 200
    assert "Multi-Offer Decision Matrix" in page.get_data(as_text=True)

    payload = {
        "weights": {"role_alignment": 5, "tech_stack_growth": 4},
        "offers": [
            {"company": "Adobe", "role": "MTS-1", "scores": {"role_alignment": 9, "tech_stack_growth": 8}},
            {"company": "Flipkart", "role": "SDE-1", "scores": {"role_alignment": 8, "tech_stack_growth": 8}},
        ],
    }

    eval_resp = client.post("/api/offers/evaluate", json=payload)
    assert eval_resp.status_code == 200
    assert eval_resp.get_json()["winner_companies"] == ["Adobe"]

    export_resp = client.post("/api/offers/export", json={**payload, "format": "markdown"})
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
