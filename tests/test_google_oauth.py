"""
Tests for Optional Google OAuth Login, Domain Allowlist Enforcement,
Verified Account Linking, Zero Token Storage, and Mocked OAuth Flow (#994).
"""

from __future__ import annotations

import sqlite3
import urllib.parse
import uuid

import pytest

from utils.google_oauth_service import (
    MINIMAL_SCOPES,
    build_google_authorize_url,
    exchange_code_for_userinfo,
    find_or_provision_google_user,
)


@pytest.fixture
def isolated_oauth_db(tmp_path, monkeypatch):
    """Create isolated SQLite DB with users schema for OAuth service unit tests."""
    db_file = str(tmp_path / "oauth_unit.db")
    conn = sqlite3.connect(db_file)
    conn.execute(
        """
        CREATE TABLE users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_verified INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            role TEXT DEFAULT 'student'
        )
        """
    )
    conn.commit()
    conn.close()

    def _connect():
        c = sqlite3.connect(db_file)
        c.row_factory = sqlite3.Row
        return c

    monkeypatch.setattr("utils.google_oauth_service._get_connection", _connect)
    return db_file


class TestGoogleOAuthService:
    def test_authorize_url_uses_minimal_scopes_and_online_access(self):
        url = build_google_authorize_url(
            redirect_uri="http://localhost:5000/auth/google/callback",
            state="csrf-state-123",
            client_id="client-123.apps.googleusercontent.com",
        )
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        assert parsed.scheme == "https"
        assert parsed.netloc == "accounts.google.com"
        assert qs["scope"] == [MINIMAL_SCOPES]
        assert qs["access_type"] == ["online"]
        assert qs["state"] == ["csrf-state-123"]

    def test_exchange_code_discards_tokens_and_returns_clean_claims(self, monkeypatch):
        monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "cid")
        monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "csec")

        def _fake_post(url, data, timeout=10.0):
            return {
                "access_token": "secret-access-token",
                "refresh_token": "secret-refresh-token",
                "id_token": "secret-id-token",
            }

        def _fake_get(url, headers=None, timeout=10.0):
            assert headers and headers["Authorization"] == "Bearer secret-access-token"
            return {
                "sub": "google-sub-999",
                "email": "Student@College.EDU",
                "email_verified": True,
                "name": "Aarav Verma",
            }

        monkeypatch.setattr("utils.google_oauth_service._http_post_form", _fake_post)
        monkeypatch.setattr("utils.google_oauth_service._http_get_json", _fake_get)

        claims = exchange_code_for_userinfo(
            code="auth-code-xyz",
            redirect_uri="http://localhost:5000/auth/google/callback",
        )
        assert claims == {
            "sub": "google-sub-999",
            "email": "student@college.edu",
            "email_verified": True,
            "name": "Aarav Verma",
        }
        assert "access_token" not in claims
        assert "refresh_token" not in claims
        assert "id_token" not in claims

    def test_provision_create_safe_verified_link_and_domain_blocks(
        self, isolated_oauth_db, monkeypatch
    ):
        monkeypatch.setenv("ALLOWED_EMAIL_DOMAINS", "college.edu")

        # 1. Blocked email domain rejected before creation
        u_bad, status_bad, _ = find_or_provision_google_user(
            {
                "sub": "sub-gmail-1",
                "email": "outsider@gmail.com",
                "email_verified": True,
                "name": "Outside User",
            }
        )
        assert u_bad is None
        assert status_bad == "blocked_domain"

        # 2. Unverified Google email rejected
        u_unver, status_unver, _ = find_or_provision_google_user(
            {
                "sub": "sub-unver-1",
                "email": "fresh@college.edu",
                "email_verified": False,
                "name": "Unverified",
            }
        )
        assert u_unver is None
        assert status_unver == "unverified_google_email"

        # 3. Allowed subdomain creates verified passwordless Google user without tokens
        u_new, status_new, _ = find_or_provision_google_user(
            {
                "sub": "sub-new-1",
                "email": "nina@cs.college.edu",
                "email_verified": True,
                "name": "Nina Patel",
            }
        )
        assert status_new == "created"
        assert u_new is not None
        assert u_new["is_verified"] == 1
        assert u_new["auth_provider"] == "google"
        assert u_new["google_sub"] == "sub-new-1"

        conn = sqlite3.connect(isolated_oauth_db)
        user_cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        assert not any("token" in c for c in user_cols if c != "verification_token")

        # 4. Existing unverified password account must NOT be linked automatically
        unver_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash, is_verified) VALUES (?, ?, ?, ?, 0)",
            (unver_id, "Pending User", "pending@college.edu", "pbkdf2:sha256:hash"),
        )
        # 5. Existing verified password account links safely keeping password login
        ver_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash, is_verified) VALUES (?, ?, ?, ?, 1)",
            (ver_id, "Verified User", "verified@college.edu", "pbkdf2:sha256:hash"),
        )
        conn.commit()
        conn.close()

        u_conflict, st_conflict, _ = find_or_provision_google_user(
            {
                "sub": "sub-pending",
                "email": "pending@college.edu",
                "email_verified": True,
                "name": "Pending User",
            }
        )
        assert u_conflict is None
        assert st_conflict == "unverified_existing_account"

        u_linked, st_linked, _ = find_or_provision_google_user(
            {
                "sub": "sub-verified",
                "email": "verified@college.edu",
                "email_verified": True,
                "name": "Verified User",
            }
        )
        assert st_linked == "linked"
        assert u_linked["id"] == ver_id
        assert u_linked["google_sub"] == "sub-verified"
        assert u_linked["auth_provider"] == "password+google"
        assert u_linked["password_hash"] == "pbkdf2:sha256:hash"


class TestGoogleOAuthFlaskRoutes:
    @pytest.fixture
    def oauth_flask_env(self, tmp_path, monkeypatch):
        import config
        from app import app
        from db.migrations import run_migrations

        db_path = str(tmp_path / "oauth_flask.db")
        monkeypatch.setattr(config, "DATABASE_PATH", db_path)
        run_migrations(db_path)

        prev_cid = app.config.get("GOOGLE_OAUTH_CLIENT_ID")
        prev_csec = app.config.get("GOOGLE_OAUTH_CLIENT_SECRET")
        prev_dom = app.config.get("ALLOWED_EMAIL_DOMAINS")

        app.config["GOOGLE_OAUTH_CLIENT_ID"] = "mock-client-id"
        app.config["GOOGLE_OAUTH_CLIENT_SECRET"] = "mock-client-secret"
        app.config["ALLOWED_EMAIL_DOMAINS"] = "college.edu"

        yield app

        for key, prev in (
            ("GOOGLE_OAUTH_CLIENT_ID", prev_cid),
            ("GOOGLE_OAUTH_CLIENT_SECRET", prev_csec),
            ("ALLOWED_EMAIL_DOMAINS", prev_dom),
        ):
            if prev is not None:
                app.config[key] = prev
            else:
                app.config.pop(key, None)

    def test_oauth_start_callback_domain_blocking_and_password_coexistence(
        self, client, oauth_flask_env, monkeypatch
    ):
        from werkzeug.security import generate_password_hash
        from utils.database import (
            create_user,
            generate_email_verification_token,
            get_user_by_email,
            verify_user_email,
        )

        # Login page shows Google option when configured
        login_page = client.get("/login")
        assert login_page.status_code == 200
        assert "/auth/google" in login_page.data.decode("utf-8")

        # 1. Invalid CSRF state rejected cleanly
        bad_state = client.get("/auth/google/callback?code=abc&state=wrong-state")
        assert bad_state.status_code == 400

        # 2. Start OAuth captures state and redirects to Google with minimal scopes
        start_resp = client.get("/auth/google", follow_redirects=False)
        assert start_resp.status_code == 302
        location = start_resp.headers["Location"]
        assert "accounts.google.com" in location
        assert "openid+email+profile" in location or "openid%20email%20profile" in location
        with client.session_transaction() as sess:
            state = sess["google_oauth_state"]

        # 3. Blocked email domain returns 403 and stores no user or token
        monkeypatch.setattr(
            "utils.google_oauth_service.exchange_code_for_userinfo",
            lambda code, redirect_uri: {
                "sub": "sub-blocked",
                "email": "blocked@personalmail.com",
                "email_verified": True,
                "name": "Blocked User",
            },
        )
        blocked_resp = client.get(f"/auth/google/callback?code=c1&state={state}")
        assert blocked_resp.status_code == 403
        assert get_user_by_email("blocked@personalmail.com") is None

        # 4. Allowed verified account links & signs in cleanly with zero tokens persisted
        existing_email = f"linked_{uuid.uuid4().hex[:8]}@college.edu"
        existing_pw = "StudentPass123!"
        uid = str(uuid.uuid4())
        create_user(uid, "Linked Student", existing_email, generate_password_hash(existing_pw))
        verify_user_email(generate_email_verification_token(uid))

        client.get("/auth/google")
        with client.session_transaction() as sess:
            state2 = sess["google_oauth_state"]

        monkeypatch.setattr(
            "utils.google_oauth_service.exchange_code_for_userinfo",
            lambda code, redirect_uri: {
                "sub": "sub-linked-123",
                "email": existing_email,
                "email_verified": True,
                "name": "Linked Student",
            },
        )
        ok_resp = client.get(
            f"/auth/google/callback?code=c2&state={state2}",
            follow_redirects=False,
        )
        assert ok_resp.status_code == 302
        with client.session_transaction() as sess:
            assert sess.get("user_id") == uid
            assert not any("token" in k and k != "auth_session_token" for k in sess.keys())

        # Password login STILL works after Google linking
        client.get("/logout")
        pw_resp = client.post(
            "/login",
            data={"email": existing_email, "password": existing_pw},
            follow_redirects=False,
        )
        assert pw_resp.status_code == 302
        with client.session_transaction() as sess:
            assert sess.get("user_id") == uid
