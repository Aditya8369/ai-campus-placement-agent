from unittest.mock import patch

import pytest

from app import app
from utils.outreach_generator import (
    OUTREACH_TEMPLATES,
    OutreachGeneratorError,
    generate_outreach_draft,
)


@pytest.mark.parametrize("template_key", list(OUTREACH_TEMPLATES.keys()))
def test_all_four_templates_generate_subject_and_body(template_key):
    draft = generate_outreach_draft(
        template_key=template_key,
        company="Google",
        role="Software Development Engineer",
        recipient_name="Ananya Rao",
        key_points="Built distributed cache in Python; Final-year CS student",
        use_ai=False,
    )

    assert draft["template"] == template_key
    assert "Google" in draft["subject"]
    assert "Software Development Engineer" in draft["subject"]
    assert "Dear Ananya Rao," in draft["body"]
    assert "Built distributed cache in Python" in draft["body"]


def test_ai_generation_used_when_api_key_configured(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    mock_response = {
        "subject": "Thank you — SDE-1 Interview at Microsoft",
        "body": "Dear Rohan,\n\nThank you for discussing distributed telemetry with me today.\n\nBest,\n[Your Name]",
    }

    with patch("utils.outreach_generator.generate_structured_json", return_value=mock_response) as mock_ai:
        draft = generate_outreach_draft(
            template_key="thank_you_interview",
            company="Microsoft",
            role="SDE-1",
            recipient_name="Rohan",
            key_points=["Discussed distributed telemetry"],
            use_ai=True,
        )

    mock_ai.assert_called_once()
    assert draft["source"] == "ai"
    assert draft["subject"] == mock_response["subject"]
    assert "distributed telemetry" in draft["body"]


def test_validation_rejects_missing_required_fields_or_invalid_template():
    with pytest.raises(OutreachGeneratorError, match="Unsupported template"):
        generate_outreach_draft(
            template_key="unknown_template",
            company="Amazon",
            role="SDE",
        )

    with pytest.raises(OutreachGeneratorError, match="Company name is required"):
        generate_outreach_draft(
            template_key="referral_request",
            company="   ",
            role="SDE",
        )

    with pytest.raises(OutreachGeneratorError, match="Target role is required"):
        generate_outreach_draft(
            template_key="offer_acceptance",
            company="Adobe",
            role="",
        )


def test_outreach_page_and_api_endpoint():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    page_resp = client.get("/outreach-generator")
    assert page_resp.status_code == 200
    html = page_resp.get_data(as_text=True)
    assert "Thank-You After Interview" in html
    assert "Follow-Up After No Reply" in html
    assert "Referral Request" in html
    assert "Offer Acceptance" in html

    api_resp = client.post(
        "/api/generate-outreach",
        json={
            "template": "offer_acceptance",
            "company": "Atlassian",
            "role": "Backend Engineer",
            "recipient_name": "Meera Nair",
            "key_points": "Excited to join the Jira Cloud team on July 1",
        },
    )
    assert api_resp.status_code == 200
    data = api_resp.get_json()
    assert data["success"] is True
    assert "Atlassian" in data["subject"]
    assert "Meera Nair" in data["body"]
