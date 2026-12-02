
from routes.common import (
    _build_application_import_preview,
    _find_application_import_duplicate,
)


def test_detects_duplicate_by_company_and_role():
    existing = [{
        "id": "app-1",
        "company_name": "Google",
        "role_title": "Software Engineer",
        "job_url": "",
    }]
    candidate = {
        "company_name": " google ",
        "role_title": "SOFTWARE ENGINEER",
        "job_url": "",
    }

    duplicate = _find_application_import_duplicate(existing, candidate)

    assert duplicate["application_id"] == "app-1"
    assert "company and role" in duplicate["reason"]


def test_detects_duplicate_by_normalized_url():
    existing = [{
        "id": "app-2",
        "company_name": "Google",
        "role_title": "SWE",
        "job_url": "https://careers.google.com/jobs/123/",
    }]
    candidate = {
        "company_name": "Other",
        "role_title": "Different",
        "job_url": "https://CAREERS.GOOGLE.COM/jobs/123",
    }

    duplicate = _find_application_import_duplicate(existing, candidate)

    assert duplicate["application_id"] == "app-2"
    assert "URL" in duplicate["reason"]


def test_preview_identifies_existing_and_csv_duplicates(monkeypatch):
    import routes.common as common

    monkeypatch.setattr(
        common,
        "get_job_applications",
        lambda student_id: [{
            "id": "existing-1",
            "company_name": "Google",
            "role_title": "Software Engineer",
            "job_url": "",
        }],
    )

    headers = ["Company", "Role"]
    mapping = {
        "company_name": "Company",
        "role_title": "Role",
    }
    rows = [
        {"Company": "Google", "Role": "Software Engineer"},
        {"Company": "Microsoft", "Role": "Developer"},
        {"Company": "Microsoft", "Role": "Developer"},
    ]

    preview = _build_application_import_preview(
        "student-1", headers, rows, mapping
    )

    assert preview[0]["duplicate_source"] == "existing"
    assert preview[0]["duplicate"]["application_id"] == "existing-1"

    assert preview[1]["duplicate"] is None

    assert preview[2]["duplicate_source"] == "csv"
    assert preview[2]["duplicate"]["application_id"] is None


def test_preview_rejects_missing_company_and_role(monkeypatch):
    import routes.common as common

    monkeypatch.setattr(common, "get_job_applications", lambda student_id: [])

    preview = _build_application_import_preview(
        "student-1",
        ["Company", "Role"],
        [{"Company": "", "Role": ""}],
        {"company_name": "Company", "role_title": "Role"},
    )

    assert "Company is required" in preview[0]["errors"]
    assert "Role title is required" in preview[0]["errors"]
    assert preview[0]["duplicate"] is None
