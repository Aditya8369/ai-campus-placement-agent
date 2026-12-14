import csv
import io
import json

import pytest
from flask import Flask

from blueprints.eligibility_checker import eligibility_bp
from utils.eligibility_engine import (
    EligibilityValidationError,
    evaluate_company_eligibility,
    export_filtered_shortlist,
)


@pytest.fixture
def standalone_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(eligibility_bp)
    return test_app


def test_categorizes_eligible_borderline_and_ineligible_accurately():
    # Student has 7.30 CGPA, 80% 10th, 80% 12th, 0 backlogs, CSE:
    # - Amazon (7.0) -> Eligible
    # - Microsoft (7.5) -> Borderline (within 0.3: 7.5 - 7.3 = 0.2)
    # - Google (8.0) -> Ineligible (short by 0.7)
    result = evaluate_company_eligibility(
        {
            "cgpa": 7.30,
            "tenth_pct": 80.0,
            "twelfth_pct": 80.0,
            "branch": "CSE",
            "backlogs": 0,
        }
    )

    by_company = {row["company"]: row for row in result["results"]}
    assert by_company["Amazon"]["status"] == "eligible"
    assert by_company["Microsoft"]["status"] == "borderline"
    assert "within 0.3" in by_company["Microsoft"]["reason_summary"]
    assert by_company["Google"]["status"] == "ineligible"
    assert "short by 0.70" in by_company["Google"]["reason_summary"]


def test_backlogs_and_branch_disqualify_even_with_high_cgpa():
    # High CGPA (9.2) but MECH branch and 1 active backlog:
    # - Google (no MECH, 0 backlogs) -> Ineligible with both reasons listed
    # - TCS (allows MECH and up to 1 backlog) -> Eligible
    result = evaluate_company_eligibility(
        {
            "cgpa": 9.2,
            "tenth_pct": 90.0,
            "twelfth_pct": 88.0,
            "branch": "MECH",
            "backlogs": 1,
        }
    )

    by_company = {row["company"]: row for row in result["results"]}
    assert by_company["Google"]["status"] == "ineligible"
    assert "Branch MECH not eligible" in by_company["Google"]["reason_summary"]
    assert "Active backlogs (1) exceed maximum allowed (0)" in by_company["Google"]["reason_summary"]
    assert by_company["TCS"]["status"] == "eligible"


def test_export_filtered_shortlist_csv_and_json():
    evaluation = evaluate_company_eligibility(
        {
            "cgpa": 7.30,
            "tenth_pct": 80.0,
            "twelfth_pct": 80.0,
            "branch": "CSE",
            "backlogs": 0,
        }
    )

    csv_text, csv_mime, csv_name = export_filtered_shortlist(
        evaluation=evaluation,
        status_filter="borderline",
        export_format="csv",
    )
    assert "text/csv" in csv_mime
    assert csv_name == "eligibility_shortlist_borderline.csv"
    parsed_rows = list(csv.reader(io.StringIO(csv_text)))
    assert parsed_rows[0][0] == "Company"
    exported_companies = {r[0] for r in parsed_rows[1:]}
    assert "Microsoft" in exported_companies
    assert "Google" not in exported_companies

    json_text, json_mime, json_name = export_filtered_shortlist(
        evaluation=evaluation,
        status_filter="eligible",
        export_format="json",
    )
    assert "application/json" in json_mime
    assert json_name == "eligibility_shortlist_eligible.json"
    parsed_json = json.loads(json_text)
    assert parsed_json["filter"] == "eligible"
    assert all(item["status"] == "eligible" for item in parsed_json["shortlist"])


def test_validation_rejects_out_of_range_inputs():
    with pytest.raises(EligibilityValidationError, match="between 0.0 and 10.0"):
        evaluate_company_eligibility(
            {"cgpa": 10.5, "tenth_pct": 80, "twelfth_pct": 80, "branch": "CSE", "backlogs": 0}
        )

    with pytest.raises(EligibilityValidationError, match="cannot be negative"):
        evaluate_company_eligibility(
            {"cgpa": 8.0, "tenth_pct": 80, "twelfth_pct": 80, "branch": "CSE", "backlogs": -1}
        )


def test_blueprint_endpoints(standalone_app):
    client = standalone_app.test_client()

    page = client.get("/eligibility-checker")
    assert page.status_code == 200
    assert "Campus Placement Eligibility" in page.get_data(as_text=True)

    eval_resp = client.post(
        "/api/eligibility/evaluate",
        json={
            "cgpa": 7.8,
            "tenth_pct": 82.0,
            "twelfth_pct": 79.0,
            "branch": "CSE",
            "backlogs": 0,
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.get_json()
    assert body["success"] is True
    assert body["counts"]["eligible"] >= 1

    export_resp = client.post(
        "/api/eligibility/export",
        json={
            "cgpa": 7.8,
            "tenth_pct": 82.0,
            "twelfth_pct": 79.0,
            "branch": "CSE",
            "backlogs": 0,
            "filter": "eligible",
            "format": "csv",
        },
    )
    assert export_resp.status_code == 200
    assert "text/csv" in export_resp.headers["Content-Type"]
