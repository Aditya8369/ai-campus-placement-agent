import json
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest
from flask import Flask

from blueprints.referral_crm import referral_crm_bp
from config import Config
from utils.referral_store import (
    ReferralStoreError,
    compute_follow_up_alert,
    create_referral_record,
    export_referrals_json,
    import_referrals_json,
    list_referral_records,
    update_referral_record,
)


@pytest.fixture
def isolated_referral_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_referral_crm.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_crm_app(isolated_referral_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-crm-secret"
    test_app.register_blueprint(referral_crm_bp)
    return test_app


def test_automatic_5_day_follow_up_alert_logic():
    ref_today = date(2026, 12, 10)

    # 4 days ago -> NOT due yet
    four_days = compute_follow_up_alert("2026-12-06", "sent", reference_date=ref_today)
    assert four_days["is_follow_up_due"] is False
    assert four_days["effective_status"] == "sent"

    # Exactly 5 days ago -> Follow-Up Due alert triggers automatically
    five_days = compute_follow_up_alert("2026-12-05", "sent", reference_date=ref_today)
    assert five_days["is_follow_up_due"] is True
    assert five_days["effective_status"] == "follow_up_due"
    assert "5d since outreach" in five_days["alert_message"]

    # Already 'referred' or 'no_response' 7 days ago -> alert suppressed
    assert compute_follow_up_alert("2026-12-03", "referred", reference_date=ref_today)["is_follow_up_due"] is False
    assert compute_follow_up_alert("2026-12-03", "no_response", reference_date=ref_today)["is_follow_up_due"] is False


def test_crud_filtering_and_json_export_import(isolated_referral_db):
    user_a = "user-crm-a"
    user_b = "user-crm-b"

    six_days_ago = (date.today() - timedelta(days=6)).isoformat()
    one_day_ago = (date.today() - timedelta(days=1)).isoformat()

    r1 = create_referral_record(
        user_id=user_a,
        payload={
            "referrer_name": "Neha Deshmukh",
            "company": "Google",
            "role": "SWE-1",
            "job_id": "G-9012",
            "outreach_date": six_days_ago,
            "status": "sent",
            "notes": "Messaged on LinkedIn",
        },
        db_path=isolated_referral_db,
    )
    assert r1["is_follow_up_due"] is True

    r2 = create_referral_record(
        user_id=user_a,
        payload={
            "referrer_name": "Siddharth Joshi",
            "company": "Microsoft",
            "role": "SDE-1",
            "job_id": "MS-441",
            "outreach_date": one_day_ago,
            "status": "drafted",
        },
        db_path=isolated_referral_db,
    )
    assert r2["is_follow_up_due"] is False

    # Filter only follow-up due records
    due_records = list_referral_records(
        user_id=user_a,
        only_follow_up_due=True,
        db_path=isolated_referral_db,
    )
    assert len(due_records) == 1
    assert due_records[0]["referrer_name"] == "Neha Deshmukh"

    # Update status to referred
    updated = update_referral_record(
        user_id=user_a,
        referral_id=r1["id"],
        updates={"status": "referred"},
        db_path=isolated_referral_db,
    )
    assert updated["status"] == "referred"
    assert updated["is_follow_up_due"] is False

    # Export JSON and import into user_b
    exported = export_referrals_json(user_id=user_a, db_path=isolated_referral_db)
    assert exported["count"] == 2

    imp = import_referrals_json(
        user_id=user_b,
        raw_payload=json.dumps(exported),
        db_path=isolated_referral_db,
    )
    assert imp["imported_count"] == 2
    assert len(list_referral_records(user_id=user_b, db_path=isolated_referral_db)) == 2


def test_validation_rejects_missing_fields_or_invalid_status(isolated_referral_db):
    with pytest.raises(ReferralStoreError, match="Referrer name is required"):
        create_referral_record(
            user_id="user-val",
            payload={"referrer_name": "", "company": "Amazon", "role": "SDE"},
            db_path=isolated_referral_db,
        )

    with pytest.raises(ReferralStoreError, match="Invalid referral status"):
        create_referral_record(
            user_id="user-val",
            payload={
                "referrer_name": "Amit",
                "company": "Amazon",
                "role": "SDE",
                "status": "unknown_stage",
            },
            db_path=isolated_referral_db,
        )


def test_referral_crm_blueprint_routes(standalone_crm_app):
    client = standalone_crm_app.test_client()

    page = client.get("/referral-crm")
    assert page.status_code == 200
    assert "Off-Campus Referral & Cold Outreach CRM" in page.get_data(as_text=True)

    create_resp = client.post(
        "/api/referrals",
        json={
            "referrer_name": "Priya Patel",
            "company": "Adobe",
            "role": "MTS-1",
            "job_id": "ADB-778",
            "outreach_date": (date.today() - timedelta(days=5)).isoformat(),
            "status": "sent",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()["referral"]
    assert created["is_follow_up_due"] is True
    assert created["effective_status"] == "follow_up_due"

    export_resp = client.get("/api/referrals/export")
    assert export_resp.status_code == 200
    assert export_resp.get_json()["count"] == 1
