import json

import pytest
from flask import Flask

from blueprints.offer_checklist import offer_checklist_bp
from utils.offer_clause_auditor import (
    OfferChecklistError,
    audit_offer_letter_clauses,
    export_offer_checklist,
)


@pytest.fixture
def standalone_checklist_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(offer_checklist_bp)
    return test_app


def test_audits_red_flag_clauses_and_includes_educational_disclaimer():
    sample_offer = """
    Congratulations on your offer!
    1. You are required to sign a 24 months service agreement / indemnity bond of Rs. 200000.
    2. Post confirmation, you must serve a 90 days notice period; buyout at the sole discretion of management.
    3. Your annual CTC includes 30% variable pay which is discretionary, and CTC includes gratuity.
    """

    result = audit_offer_letter_clauses(
        offer_text=sample_offer,
        checked_clause_ids=["probation_confirmation"],
        company_name="Acme IT Services",
    )

    assert result["is_legal_advice"] is False
    assert "Educational Guidance Only" in result["disclaimer"]
    assert "Not Legal Advice" in result["disclaimer"]

    by_id = {c["id"]: c for c in result["clauses"]}
    assert by_id["training_bond_clawback"]["has_red_flag"] is True
    assert by_id["notice_period_buyout"]["has_red_flag"] is True
    assert by_id["ctc_variable_deductions"]["has_red_flag"] is True
    assert by_id["probation_confirmation"]["is_verified"] is True

    assert result["summary"]["red_flags_detected"] == 3
    assert len(result["hr_clarifying_questions"]) >= 3


def test_export_offer_checklist_markdown_and_json():
    audit = audit_offer_letter_clauses(
        offer_text="Notice period is 90 days notice post confirmation.",
        checked_clause_ids=["ctc_variable_deductions"],
        company_name="FinTech India",
    )

    md_text, md_mime, md_name = export_offer_checklist(audit, export_format="markdown")
    assert "text/markdown" in md_mime
    assert md_name == "offer_letter_clause_checklist.md"
    assert "Educational Guidance Only" in md_text
    assert "## Summary of Polite Questions to Ask HR" in md_text

    json_text, json_mime, json_name = export_offer_checklist(audit, export_format="json")
    assert "application/json" in json_mime
    assert json_name == "offer_letter_clause_checklist.json"
    parsed = json.loads(json_text)
    assert parsed["schema"] == "campus-offer-clause-checklist-v1"
    assert parsed["is_legal_advice"] is False


def test_empty_submission_raises_validation_error():
    with pytest.raises(OfferChecklistError, match="paste offer-letter text"):
        audit_offer_letter_clauses(offer_text="   ", checked_clause_ids=[])


def test_offer_checklist_blueprint_routes(standalone_checklist_app):
    client = standalone_checklist_app.test_client()

    page = client.get("/offer-checklist")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Offer-Letter Clause Checklist (India Campus Edition)" in html
    assert "Educational Guidance Only" in html

    payload = {
        "company_name": "CloudWorks",
        "offer_text": "Joining bonus is subject to 100% recovery of joining bonus if leaving within 12 months.",
        "checked_clause_ids": ["training_bond_clawback"],
    }
    audit_resp = client.post("/api/offer-checklist/audit", json=payload)
    assert audit_resp.status_code == 200
    assert audit_resp.get_json()["summary"]["red_flags_detected"] == 1

    export_resp = client.post("/api/offer-checklist/export", json={**payload, "format": "markdown"})
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
