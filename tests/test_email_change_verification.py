"""
Unit tests for Email Address Change with Verification (#405).
"""

import json
import sqlite3
import pytest
from routes import create_app
from utils.email_change_service import EmailChangeService, _get_db_connection


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as client:
        yield client


def _setup_test_user(user_id: str, email: str):
    conn = _get_db_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT,
                    is_verified INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("INSERT OR REPLACE INTO users (id, email) VALUES (?, ?)", (user_id, email.lower()))
    finally:
        conn.close()


def test_email_change_lifecycle():
    user = "email_user_405"
    old_email = "old.student@college.edu"
    new_email = "new.student@domain.org"

    _setup_test_user(user, old_email)

    # 1. Request email change
    success, msg, token = EmailChangeService.request_email_change(user, new_email)
    assert success is True
    assert token is not None

    # Verify old email is still active in users table
    conn = _get_db_connection()
    current = conn.execute("SELECT email FROM users WHERE id = ?", (user,)).fetchone()
    assert current["email"] == old_email
    conn.close()

    # 2. Verify pending request inspection
    pending = EmailChangeService.get_pending_request(user)
    assert pending is not None
    assert pending["pending_new_email"] == new_email

    # 3. Complete email verification with token
    res = EmailChangeService.verify_email_change(token)
    assert res["success"] is True
    assert res["new_email"] == new_email

    # Check database now holds new email
    conn = _get_db_connection()
    updated = conn.execute("SELECT email FROM users WHERE id = ?", (user,)).fetchone()
    assert updated["email"] == new_email
    conn.close()


def test_email_change_already_used_and_expired():
    user = "email_user_405_used"
    _setup_test_user(user, "user1@test.com")

    # Request change
    success, _, token = EmailChangeService.request_email_change(user, "user1_new@test.com")
    assert success is True

    # Use once
    res1 = EmailChangeService.verify_email_change(token)
    assert res1["success"] is True

    # Try using again -> already used error
    res2 = EmailChangeService.verify_email_change(token)
    assert res2["success"] is False
    assert res2["error_code"] == "ALREADY_USED"

    # Test expired token
    success2, _, token2 = EmailChangeService.request_email_change(user, "user1_new2@test.com")
    conn = _get_db_connection()
    with conn:
        conn.execute("UPDATE pending_email_changes SET expires_at = 100 WHERE user_id = ?", (user,))
    conn.close()

    res_exp = EmailChangeService.verify_email_change(token2)
    assert res_exp["success"] is False
    assert res_exp["error_code"] == "EXPIRED"


def test_email_enumeration_defense():
    # User B tries to switch to User A's already registered email
    _setup_test_user("user_a", "alice@corp.com")
    _setup_test_user("user_b", "bob@corp.com")

    success, msg, token = EmailChangeService.request_email_change("user_b", "alice@corp.com")
    # Returns generic success to protect enumeration without issuing real token
    assert success is True
    assert token is None
    assert "eligible" in msg.lower()


def test_email_change_api_routes(client):
    user = "api_email_user_405"
    _setup_test_user(user, "api_old@test.com")

    with client.session_transaction() as s:
        s["user_id"] = user

    # 1. HTML Settings View
    view_res = client.get("/settings/email")
    assert view_res.status_code == 200
    assert b"Change Account Email" in view_res.data

    # 2. API Request
    req_res = client.post("/api/user/email-change/request", json={
        "new_email": "api_new@test.com"
    })
    assert req_res.status_code == 200
    r_data = json.loads(req_res.data)
    token = r_data["verification_token"]
    assert token is not None

    # 3. HTML Verification View
    verify_html_res = client.get(f"/verify-email-change/{token}")
    assert verify_html_res.status_code == 200
    assert b"Email Address Updated" in verify_html_res.data

    # Verify email updated in users table
    conn = _get_db_connection()
    user_row = conn.execute("SELECT email FROM users WHERE id = ?", (user,)).fetchone()
    assert user_row["email"] == "api_new@test.com"
    conn.close()


def test_email_change_revokes_other_sessions_and_cancel_secures_account(tmp_path, monkeypatch):
    """Verify other auth_sessions end on email change and cancel link secures account (#995)."""
    import time

    db_file = str(tmp_path / "email_change_sessions.db")
    monkeypatch.setattr("utils.email_change_service.DB_PATH", db_file)

    conn = _get_db_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT,
                    is_verified INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE auth_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    client_label TEXT,
                    created_at REAL,
                    last_seen_at REAL,
                    revoked_at REAL
                )
            """)
            uid = "sess_user_995"
            conn.execute(
                "INSERT INTO users (id, email) VALUES (?, ?)",
                (uid, "old.addr@college.edu"),
            )
            now = time.time()
            conn.execute(
                "INSERT INTO auth_sessions (id, user_id, token_hash, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?)",
                ("sess_current", uid, "h1", now, now),
            )
            conn.execute(
                "INSERT INTO auth_sessions (id, user_id, token_hash, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?)",
                ("sess_other", uid, "h2", now, now),
            )
    finally:
        conn.close()

    details = EmailChangeService.request_email_change_with_details(uid, "new.addr@alumni.org")
    assert details["success"] is True
    assert details["verification_token"] is not None
    assert details["cancel_token"] is not None
    assert details["old_email"] == "old.addr@college.edu"

    verify_res = EmailChangeService.verify_email_change(
        details["verification_token"], current_session_id="sess_current"
    )
    assert verify_res["success"] is True
    assert verify_res["ended_sessions"] == 1

    conn = _get_db_connection()
    rows = {
        r["id"]: r["revoked_at"]
        for r in conn.execute("SELECT id, revoked_at FROM auth_sessions WHERE user_id = ?", (uid,)).fetchall()
    }
    assert rows["sess_current"] is None
    assert rows["sess_other"] is not None
    conn.close()

    # Clicking cancel-and-secure link from old inbox reverts address and revokes all sessions
    cancel_res = EmailChangeService.cancel_and_secure_by_token(details["cancel_token"])
    assert cancel_res["success"] is True
    assert cancel_res["reverted_email"] is True

    conn = _get_db_connection()
    email_row = conn.execute("SELECT email FROM users WHERE id = ?", (uid,)).fetchone()
    curr_row = conn.execute("SELECT revoked_at FROM auth_sessions WHERE id = 'sess_current'").fetchone()
    assert email_row["email"] == "old.addr@college.edu"
    assert curr_row["revoked_at"] is not None
    conn.close()


def test_email_change_routes_send_both_notifications_and_enforce_password(
    tmp_path, monkeypatch
):
    """Verify password enforcement, verification mail to new email, security alert to old email, and no enum leak (#995)."""
    import uuid
    import config
    from app import app
    from db.migrations import run_migrations
    from werkzeug.security import generate_password_hash
    from utils.database import create_auth_session, create_user, get_active_auth_sessions, get_user_by_id, verify_user_email, generate_email_verification_token

    db_path = str(tmp_path / "flask_email_change.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_path)
    run_migrations(db_path)

    sent_emails = []
    monkeypatch.setattr(
        "routes.auth.email_service.send_email",
        lambda recipient_email, subject, html_content, plain_text="": sent_emails.append(
            {
                "to": recipient_email,
                "subject": subject,
                "html": html_content,
                "text": plain_text,
            }
        )
        or True,
    )

    uid = str(uuid.uuid4())
    old_email = "student.old@college.edu"
    new_email = "student.new@gmail.com"
    pw = "CurrentPass123!"
    create_user(uid, "Kavya Student", old_email, generate_password_hash(pw))
    verify_user_email(generate_email_verification_token(uid))

    other_uid = str(uuid.uuid4())
    create_user(other_uid, "Taken User", "taken@gmail.com", generate_password_hash(pw))

    sess_current = create_auth_session(uid, "Chrome")
    sess_other = create_auth_session(uid, "Phone")

    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        with test_client.session_transaction() as s:
            s["user_id"] = uid
            s["auth_session_id"] = sess_current["id"]

        # 1. Profile links to /settings/email
        prof_resp = test_client.get("/profile")
        assert prof_resp.status_code == 200
        assert "/settings/email" in prof_resp.data.decode("utf-8")

        # 2. Wrong password returns 403 and sends no email
        bad_pw_resp = test_client.post(
            "/settings/email",
            data={"new_email": new_email, "confirm_password": "WrongPassword!"},
        )
        assert bad_pw_resp.status_code == 403
        assert len(sent_emails) == 0

        # 3. Duplicate existing email suppressed without revealing existence or sending emails
        dup_resp = test_client.post(
            "/settings/email",
            data={"new_email": "taken@gmail.com", "confirm_password": pw},
            follow_redirects=True,
        )
        assert dup_resp.status_code == 200
        assert b"If the email is eligible" in dup_resp.data
        assert len(sent_emails) == 0

        # 4. Valid request sends verification to NEW address and cancel alert to OLD address
        req_resp = test_client.post(
            "/settings/email",
            data={"new_email": new_email, "confirm_password": pw},
            follow_redirects=False,
        )
        assert req_resp.status_code == 302
        assert len(sent_emails) == 2
        recipients = {m["to"]: m for m in sent_emails}
        assert new_email in recipients
        assert old_email in recipients
        assert "/verify-email-change/" in recipients[new_email]["html"]
        assert "/cancel-email-change/" in recipients[old_email]["html"]

        # Extract token and confirm email has NOT changed yet
        assert get_user_by_id(uid)["email"] == old_email

        verify_token = recipients[new_email]["html"].split("/verify-email-change/")[1].split('"')[0]
        verify_resp = test_client.get(f"/verify-email-change/{verify_token}")
        assert verify_resp.status_code == 200
        assert get_user_by_id(uid)["email"] == new_email

        # Confirm other session ended while current session stayed active
        active_ids = {row["id"] for row in get_active_auth_sessions(uid)}
        assert sess_current["id"] in active_ids
        assert sess_other["id"] not in active_ids

