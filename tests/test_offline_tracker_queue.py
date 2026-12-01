"""Server and page support for application changes queued while offline (#933)."""

import uuid

import pytest
from app import app
from db.tracker import get_job_applications


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        yield test_client


def _sign_in(client, student_id):
    with client.session_transaction() as flask_session:
        flask_session["user_id"] = student_id


def _queued_create(client_request_id, owner):
    return {
        "company_name": "Acme",
        "role_title": "SDE Intern",
        "client_request_id": client_request_id,
        "queued_for": owner,
    }


def test_replayed_create_saves_one_record(client):
    student = f"offline-{uuid.uuid4().hex[:8]}"
    _sign_in(client, student)
    payload = _queued_create(str(uuid.uuid4()), student)

    first = client.post("/api/applications", json=payload)
    second = client.post("/api/applications", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.get_json()["duplicate"] is True
    assert second.get_json()["app_id"] == first.get_json()["app_id"]
    assert len(get_job_applications(student_id=student)) == 1


def test_change_queued_by_another_account_is_refused(client):
    student = f"offline-{uuid.uuid4().hex[:8]}"
    _sign_in(client, student)

    res = client.post("/api/applications", json=_queued_create(str(uuid.uuid4()), "someone-else"))

    assert res.status_code == 409
    assert get_job_applications(student_id=student) == []


def test_tracker_page_includes_queue_panel(client):
    _sign_in(client, "offline-page-student")

    html = client.get("/applications").get_data(as_text=True)

    assert 'id="offlineQueuePanel"' in html
    assert "js/modules/tracker_offline.js" in html
