"""
Unit and Integration Tests for Urgent Announcements Banner (#924).
===================================================================
Tests cover:
1. Database schema and migration 019 initialization.
2. Time window boundaries (active only within start <= now <= end).
3. Per-user dismissal persistence (dismissed announcements stay hidden).
4. Unauthenticated / session-based dismissal tracking.
5. Role-based access control (only admins create, update, or delete).
6. HTML and XSS escaping (sanitizes text, prevents malicious scripts).
7. Input validation (length <= 500 characters, safe URL protocols).
8. Admin audit logging on create, update, and delete actions.
9. Jinja context processor and base template banner rendering.
"""

import html
import pytest
from datetime import datetime, timedelta, timezone

from app import app
from utils.database import get_db_connection
from utils.announcement_service import (
    init_announcements_schema,
    validate_and_sanitize_announcement_data,
    create_announcement,
    update_announcement,
    delete_announcement,
    get_announcement,
    get_active_announcements,
    dismiss_announcement,
    get_announcement_audit_logs,
    MAX_TEXT_LENGTH,
)


@pytest.fixture(autouse=True)
def clean_announcements_database():
    """Ensure announcements tables are fresh between tests."""
    conn = get_db_connection()
    try:
        init_announcements_schema(conn)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM announcement_dismissals")
        cursor.execute("DELETE FROM announcement_audit_logs")
        cursor.execute("DELETE FROM announcements")
        conn.commit()
    finally:
        conn.close()
    yield


@pytest.fixture
def client():
    """Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def admin_client(client):
    """Flask client with administrative session."""
    with client.session_transaction() as sess:
        sess["user_id"] = "admin_user_01"
        sess["is_admin"] = True
        sess["user_role"] = "admin"
    return client


class TestAnnouncementTimeWindows:
    """Verifies active announcements appear strictly within time windows."""

    def test_announcement_visible_within_window(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start_time = fixed_now - timedelta(hours=2)
        end_time = fixed_now + timedelta(hours=2)

        ann = create_announcement(
            admin_id="admin_1",
            text="Placement drive registration open.",
            severity="info",
            start_time=start_time,
            end_time=end_time,
        )

        active = get_active_announcements(now_dt=fixed_now)
        assert len(active) == 1
        assert active[0]["id"] == ann["id"]
        assert active[0]["text"] == "Placement drive registration open."

    def test_announcement_hidden_before_start_time(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start_time = fixed_now + timedelta(minutes=30)
        end_time = fixed_now + timedelta(hours=4)

        create_announcement(
            admin_id="admin_1",
            text="Upcoming maintenance tonight.",
            severity="warning",
            start_time=start_time,
            end_time=end_time,
        )

        active = get_active_announcements(now_dt=fixed_now)
        assert len(active) == 0

    def test_announcement_hidden_after_end_time(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start_time = fixed_now - timedelta(days=2)
        end_time = fixed_now - timedelta(minutes=5)

        create_announcement(
            admin_id="admin_1",
            text="Yesterday's drive reminder.",
            severity="info",
            start_time=start_time,
            end_time=end_time,
        )

        active = get_active_announcements(now_dt=fixed_now)
        assert len(active) == 0

    def test_inactive_announcement_hidden_even_inside_window(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start_time = fixed_now - timedelta(hours=1)
        end_time = fixed_now + timedelta(hours=1)

        create_announcement(
            admin_id="admin_1",
            text="Disabled announcement.",
            severity="info",
            start_time=start_time,
            end_time=end_time,
            is_active=False,
        )

        active = get_active_announcements(now_dt=fixed_now)
        assert len(active) == 0

    def test_priority_ordering_warning_before_info(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start_time = fixed_now - timedelta(hours=1)
        end_time = fixed_now + timedelta(hours=1)

        ann_info = create_announcement(
            admin_id="admin_1",
            text="Regular campus newsletter.",
            severity="info",
            start_time=start_time,
            end_time=end_time,
        )
        ann_warning = create_announcement(
            admin_id="admin_1",
            text="Urgent: Submit documents by 2 PM!",
            severity="warning",
            start_time=start_time,
            end_time=end_time,
        )

        active = get_active_announcements(now_dt=fixed_now)
        assert len(active) == 2
        # Warning severity must appear first
        assert active[0]["id"] == ann_warning["id"]
        assert active[1]["id"] == ann_info["id"]


class TestAnnouncementDismissals:
    """Verifies that dismissed announcements stay dismissed per user."""

    def test_dismissal_removes_announcement_for_specific_user_only(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start = fixed_now - timedelta(hours=1)
        end = fixed_now + timedelta(hours=1)

        ann = create_announcement(
            admin_id="admin_1",
            text="Important placement mock test tomorrow.",
            severity="warning",
            start_time=start,
            end_time=end,
        )

        user_alice = "student_alice_101"
        user_bob = "student_bob_102"

        # Initially visible to both
        assert len(get_active_announcements(
            user_id=user_alice, now_dt=fixed_now
        )) == 1
        assert len(get_active_announcements(
            user_id=user_bob, now_dt=fixed_now
        )) == 1

        # Alice dismisses the announcement
        dismiss_announcement(announcement_id=ann["id"], user_id=user_alice)

        # Alice no longer sees it
        alice_active = get_active_announcements(
            user_id=user_alice, now_dt=fixed_now
        )
        assert len(alice_active) == 0

        # Bob STILL sees it
        bob_active = get_active_announcements(
            user_id=user_bob, now_dt=fixed_now
        )
        assert len(bob_active) == 1
        assert bob_active[0]["id"] == ann["id"]

    def test_dismissal_persists_across_multiple_queries(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start = fixed_now - timedelta(hours=1)
        end = fixed_now + timedelta(hours=1)

        ann = create_announcement(
            admin_id="admin_1",
            text="Dismissal persistence test.",
            severity="info",
            start_time=start,
            end_time=end,
        )

        user_id = "student_carol_103"
        dismiss_announcement(announcement_id=ann["id"], user_id=user_id)

        # Query multiple times simulating repeated page loads
        for _ in range(3):
            active = get_active_announcements(
                user_id=user_id, now_dt=fixed_now
            )
            assert len(active) == 0

    def test_session_based_dismissal_for_guest(self):
        fixed_now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)
        start = fixed_now - timedelta(hours=1)
        end = fixed_now + timedelta(hours=1)

        ann = create_announcement(
            admin_id="admin_1",
            text="Welcome guest students.",
            severity="info",
            start_time=start,
            end_time=end,
        )

        mock_session = {"dismissed_announcements": []}
        dismiss_announcement(announcement_id=ann["id"], session=mock_session)

        assert ann["id"] in mock_session["dismissed_announcements"]
        active = get_active_announcements(
            user_id=None,
            session_dismissed_ids=mock_session["dismissed_announcements"],
            now_dt=fixed_now,
        )
        assert len(active) == 0


class TestAnnouncementSecurityAndPermissions:
    """Verifies only administrators can create, edit, or delete notices."""

    def test_non_admin_cannot_access_admin_announcements_view(self, client):
        res = client.get("/admin/announcements")
        assert res.status_code == 403

    def test_admin_can_access_admin_announcements_view(self, admin_client):
        res = admin_client.get("/admin/announcements")
        assert res.status_code == 200
        assert b"Urgent Announcements" in res.data

    def test_non_admin_cannot_create_announcement(self, client):
        payload = {
            "text": "Unauthorized announcement attempt",
            "severity": "info",
            "start_time": "2026-12-01T10:00:00Z",
            "end_time": "2026-12-01T20:00:00Z",
        }
        res = client.post("/api/admin/announcements", json=payload)
        assert res.status_code == 403

    def test_admin_can_create_announcement(self, admin_client):
        payload = {
            "text": "TCS Ninja drive registration closes today.",
            "severity": "warning",
            "start_time": "2026-12-01T08:00:00Z",
            "end_time": "2026-12-01T18:00:00Z",
            "link_url": "/companies",
            "link_label": "Apply Now",
        }
        res = admin_client.post("/api/admin/announcements", json=payload)
        assert res.status_code == 201
        data = res.get_json()
        assert data["success"] is True
        assert data["announcement"]["severity"] == "warning"
        assert data["announcement"]["link_url"] == "/companies"

    def test_non_admin_cannot_update_announcement(self, client):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=4)
        ann = create_announcement(
            "admin", "Original text", "info", start, end
        )

        res = client.post(
            f"/api/admin/announcements/{ann['id']}/update",
            json={"text": "Hacked"},
        )
        assert res.status_code == 403

    def test_admin_can_update_announcement(self, admin_client):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=4)
        ann = create_announcement(
            "admin", "Original text", "info", start, end
        )

        res = admin_client.post(
            f"/api/admin/announcements/{ann['id']}/update",
            json={
                "text": "Updated official announcement text",
                "severity": "warning",
            },
        )
        assert res.status_code == 200
        data = res.get_json()
        assert (
            data["announcement"]["text"]
            == "Updated official announcement text"
        )
        assert data["announcement"]["severity"] == "warning"

    def test_non_admin_cannot_delete_announcement(self, client):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=4)
        ann = create_announcement("admin", "Text", "info", start, end)

        res = client.delete(f"/api/admin/announcements/{ann['id']}")
        assert res.status_code == 403

    def test_admin_can_delete_announcement(self, admin_client):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=4)
        ann = create_announcement("admin", "To be deleted", "info", start, end)

        res = admin_client.delete(f"/api/admin/announcements/{ann['id']}")
        assert res.status_code == 200
        assert get_announcement(ann["id"]) is None


class TestAnnouncementEscapingAndValidation:
    """Verifies length limits, date validation, and HTML / XSS prevention."""

    def test_xss_script_tags_are_escaped(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)
        xss_payload = "<script>alert('pwned')</script>"

        cleaned = validate_and_sanitize_announcement_data(
            text=xss_payload,
            severity="info",
            start_time=start,
            end_time=end,
        )

        assert "<script>" not in cleaned["text"]
        assert html.escape(xss_payload) in cleaned["text"]

    def test_xss_img_onerror_is_escaped(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)
        xss_payload = (
            'Notice: <img src="x" onerror="stealCookies()"/> drive delayed'
        )

        cleaned = validate_and_sanitize_announcement_data(
            text=xss_payload,
            severity="warning",
            start_time=start,
            end_time=end,
        )

        assert "<img" not in cleaned["text"]
        assert "&lt;img" in cleaned["text"]

    def test_text_length_limit_enforced(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)
        oversized_text = "A" * (MAX_TEXT_LENGTH + 1)

        with pytest.raises(ValueError, match="exceeds maximum length"):
            validate_and_sanitize_announcement_data(
                text=oversized_text,
                start_time=start,
                end_time=end,
            )

    def test_invalid_severity_rejected(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        with pytest.raises(ValueError, match="Invalid severity"):
            validate_and_sanitize_announcement_data(
                text="Some notice",
                severity="critical_danger",
                start_time=start,
                end_time=end,
            )

    def test_start_time_after_end_time_rejected(self):
        now = datetime.now(timezone.utc)
        start = now + timedelta(hours=5)
        end = now + timedelta(hours=2)

        with pytest.raises(
            ValueError, match="start_time must be strictly before end_time"
        ):
            validate_and_sanitize_announcement_data(
                text="Some notice",
                start_time=start,
                end_time=end,
            )

    def test_unsafe_link_protocol_rejected(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=2)

        with pytest.raises(ValueError, match="Invalid link URL"):
            validate_and_sanitize_announcement_data(
                text="Click here",
                start_time=start,
                end_time=end,
                link_url="javascript:alert(document.cookie)",
            )


class TestAnnouncementAuditLogging:
    """Verifies audit trail creation on create, update, and delete actions."""

    def test_audit_logs_recorded_for_lifecycle(self):
        start = datetime.now(timezone.utc)
        end = start + timedelta(hours=3)

        # 1. Create
        ann = create_announcement(
            admin_id="officer_sharma",
            text="Initial audit announcement",
            severity="info",
            start_time=start,
            end_time=end,
            ip_address="192.168.1.10",
        )
        logs = get_announcement_audit_logs(announcement_id=ann["id"])
        assert len(logs) == 1
        assert logs[0]["action"] == "create"
        assert logs[0]["admin_id"] == "officer_sharma"

        # 2. Update
        update_announcement(
            admin_id="officer_sharma",
            announcement_id=ann["id"],
            text="Modified audit announcement",
            ip_address="192.168.1.10",
        )
        logs = get_announcement_audit_logs(announcement_id=ann["id"])
        assert len(logs) == 2
        assert logs[0]["action"] == "update"

        # 3. Delete
        delete_announcement(
            admin_id="super_admin",
            announcement_id=ann["id"],
            ip_address="10.0.0.1",
        )
        logs = get_announcement_audit_logs(announcement_id=ann["id"])
        assert len(logs) == 3
        assert logs[0]["action"] == "delete"
        assert logs[0]["admin_id"] == "super_admin"


class TestAnnouncementBannerTemplateIntegration:
    """Verifies active announcements render in HTML templates safely."""

    def test_active_announcement_renders_on_homepage(self, client):
        start = datetime.now(timezone.utc) - timedelta(minutes=10)
        end = datetime.now(timezone.utc) + timedelta(hours=2)

        ann = create_announcement(
            admin_id="admin_1",
            text="Auditorium rehearsal at 4 PM.",
            severity="warning",
            start_time=start,
            end_time=end,
            link_url="/companies",
            link_label="See Details",
        )

        res = client.get("/")
        assert res.status_code == 200
        html_content = res.get_data(as_text=True)

        assert "Auditorium rehearsal at 4 PM." in html_content
        assert "alert-warning" in html_content
        assert f"announcement-{ann['id']}" in html_content
        assert "/companies" in html_content
        assert "See Details" in html_content

    def test_xss_in_template_remains_safe(self, client):
        start = datetime.now(timezone.utc) - timedelta(minutes=10)
        end = datetime.now(timezone.utc) + timedelta(hours=2)

        create_announcement(
            admin_id="admin_1",
            text="Notice <script>alert('xss')</script>",
            severity="info",
            start_time=start,
            end_time=end,
        )

        res = client.get("/")
        assert res.status_code == 200
        html_content = res.get_data(as_text=True)

        # Unescaped tag must NOT appear
        assert "<script>alert('xss')</script>" not in html_content
        # Escaped safe version must appear
        safe_entity = "&lt;script&gt;"
        assert safe_entity in html_content

    def test_dismissal_api_hides_banner_on_subsequent_request(self, client):
        start = datetime.now(timezone.utc) - timedelta(minutes=10)
        end = datetime.now(timezone.utc) + timedelta(hours=2)

        ann = create_announcement(
            admin_id="admin_1",
            text="Dismissable drive notification.",
            severity="info",
            start_time=start,
            end_time=end,
        )

        # 1. Initially visible
        res1 = client.get("/")
        assert "Dismissable drive notification." in res1.get_data(as_text=True)

        # 2. Dismiss via API
        dismiss_res = client.post(f"/api/announcements/{ann['id']}/dismiss")
        assert dismiss_res.status_code == 200

        # 3. Subsequent request hides banner
        res2 = client.get("/")
        assert (
            "Dismissable drive notification."
            not in res2.get_data(as_text=True)
        )
