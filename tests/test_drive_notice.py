import pytest
from flask import Flask

from blueprints.drive_notice import drive_notice_bp
from utils.drive_notice_engine import (
    DriveNoticeError,
    generate_multi_channel_drive_notices,
)


@pytest.fixture
def standalone_notice_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(drive_notice_bp)
    return test_app


def test_generates_whatsapp_broadcast_and_formal_email_notices():
    notice = generate_multi_channel_drive_notices(
        {
            "company_name": "Atlassian",
            "role_title": "SDE-1",
            "drive_type": "Full-Time Placement (FTE)",
            "ctc_or_stipend": "48 LPA",
            "job_location": "Bengaluru / Remote",
            "registration_link": "https://tnp.campus.edu/atlassian",
            "registration_deadline": "December 12, 2026, 5:00 PM IST",
            "eligibility_criteria": "B.E. CSE/IT\nMin 8.0 CGPA\n0 Active Backlogs",
            "selection_rounds": "Online Assessment\nTechnical Interviews\nValues Round",
            "coordinator_name": "Aditya Mahajan",
        }
    )

    wa = notice["whatsapp_telegram_message"]
    assert "*CAMPUS RECRUITMENT DRIVE: ATLASSIAN*" in wa
    assert "48 LPA" in wa
    assert "https://tnp.campus.edu/atlassian" in wa

    assert "[Campus Placement Notice] Atlassian — SDE-1" in notice["formal_email_subject"]
    assert "Dear Final-Year Students," in notice["formal_email_body"]
    assert "## WhatsApp / Telegram Broadcast Copy" in notice["markdown_export"]


def test_validation_guards_require_company_role_and_deadline():
    with pytest.raises(DriveNoticeError, match="Company name is required"):
        generate_multi_channel_drive_notices({"company_name": ""})

    with pytest.raises(DriveNoticeError, match="Role title is required"):
        generate_multi_channel_drive_notices({"company_name": "Barclays", "role_title": ""})

    with pytest.raises(DriveNoticeError, match="Registration deadline is required"):
        generate_multi_channel_drive_notices(
            {"company_name": "Barclays", "role_title": "BA3", "registration_deadline": ""}
        )


def test_drive_notice_blueprint_routes(standalone_notice_app):
    client = standalone_notice_app.test_client()

    page = client.get("/drive-notice")
    assert page.status_code == 200
    assert "Placement Coordinator / Study-Group Drive Notice Formatter" in page.get_data(as_text=True)

    payload = {
        "company_name": "PubMatic",
        "role_title": "Associate Software Engineer",
        "ctc_or_stipend": "12 LPA",
        "registration_deadline": "December 15, 2026",
    }
    fmt_resp = client.post("/api/drive-notice/format", json=payload)
    assert fmt_resp.status_code == 200
    assert fmt_resp.get_json()["success"] is True

    export_resp = client.post("/api/drive-notice/export.md", json=payload)
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
    assert b"# Campus Drive Notice: PubMatic" in export_resp.data
