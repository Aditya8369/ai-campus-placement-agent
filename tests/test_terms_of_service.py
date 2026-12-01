"""
Tests for Plain-Language Terms of Service, Registration Acceptance Tracking,
Version-Change Re-Acceptance Prompt on Login, and Footer / Registration Links (#992).
"""

from __future__ import annotations

import sqlite3
import types
import uuid
from datetime import datetime, timezone

import pytest

from utils.terms_service import (
    DEFAULT_TERMS_VERSION,
    get_terms_history,
    get_user_terms_status,
    has_terms_acceptance_in_request,
    needs_terms_reacceptance,
    record_terms_acceptance,
)


@pytest.fixture
def isolated_terms_db(tmp_path, monkeypatch):
    """Create an isolated SQLite DB with minimal users schema for service tests."""
    db_file = str(tmp_path / "terms_test.db")
    conn = sqlite3.connect(db_file)
    conn.execute(
        """
        CREATE TABLE users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()

    def _connect():
        c = sqlite3.connect(db_file)
        c.row_factory = sqlite3.Row
        return c

    monkeypatch.setattr("utils.terms_service._get_connection", _connect)
    return db_file


class TestTermsServiceAndAcceptance:
    def test_record_acceptance_and_version_bump_prompt_once(self, isolated_terms_db):
        import sqlite3 as _sq

        user_id = str(uuid.uuid4())
        conn = _sq.connect(isolated_terms_db)
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
            (user_id, "Priya Student", "priya@campus.edu", "hashed"),
        )
        conn.commit()
        conn.close()

        t1 = datetime(2026, 5, 1, 10, 0, tzinfo=timezone.utc)
        rec1 = record_terms_acceptance(
            user_id=user_id,
            terms_version=DEFAULT_TERMS_VERSION,
            source="registration",
            accepted_at=t1,
        )
        assert rec1["terms_version"] == DEFAULT_TERMS_VERSION
        assert rec1["accepted_at"] == t1.isoformat()

        conn = _sq.connect(isolated_terms_db)
        conn.row_factory = _sq.Row
        user_row = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        conn.close()

        assert user_row["terms_version_accepted"] == DEFAULT_TERMS_VERSION
        assert user_row["terms_accepted_at"] == t1.isoformat()
        assert needs_terms_reacceptance(user_row, current_version=DEFAULT_TERMS_VERSION) is False

        # Bumping Terms version prompts existing user once
        assert needs_terms_reacceptance(user_row, current_version="2.0") is True

        t2 = datetime(2026, 6, 15, 14, 30, tzinfo=timezone.utc)
        record_terms_acceptance(
            user_id=user_id,
            terms_version="2.0",
            source="reaccept",
            accepted_at=t2,
        )

        conn = _sq.connect(isolated_terms_db)
        conn.row_factory = _sq.Row
        updated_user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())
        conn.close()

        assert updated_user["terms_version_accepted"] == "2.0"
        assert updated_user["terms_accepted_at"] == t2.isoformat()
        assert needs_terms_reacceptance(updated_user, current_version="2.0") is False

        history = get_terms_history(user_id)
        assert [item["terms_version"] for item in history] == ["2.0", DEFAULT_TERMS_VERSION]
        assert history[0]["source"] == "reaccept"
        assert history[1]["source"] == "registration"

        status_obj = get_user_terms_status(user_id)
        assert status_obj["terms_version_accepted"] == "2.0"

    def test_request_acceptance_helper_validates_checkbox_values(self):
        accepted_req = types.SimpleNamespace(form={"accept_terms": "on"}, is_json=False)
        rejected_req = types.SimpleNamespace(form={}, is_json=False)
        explicit_false = types.SimpleNamespace(form={"accept_terms": "false"}, is_json=False)

        assert has_terms_acceptance_in_request(accepted_req, allow_legacy_test_omission=False) is True
        assert has_terms_acceptance_in_request(rejected_req, allow_legacy_test_omission=False) is False
        assert has_terms_acceptance_in_request(explicit_false, allow_legacy_test_omission=True) is False


class TestTermsRoutesAndAuthFlows:
    @pytest.fixture
    def terms_app_env(self, tmp_path, monkeypatch):
        import config
        from app import app
        from db.migrations import run_migrations

        db_path = str(tmp_path / "terms_flask.db")
        monkeypatch.setattr(config, "DATABASE_PATH", db_path)
        run_migrations(db_path)

        prev_enforce = app.config.get("ENFORCE_TERMS_IN_TESTS")
        prev_ver = app.config.get("CURRENT_TERMS_VERSION")
        app.config["ENFORCE_TERMS_IN_TESTS"] = True
        app.config["CURRENT_TERMS_VERSION"] = "1.0"
        yield app
        if prev_enforce is not None:
            app.config["ENFORCE_TERMS_IN_TESTS"] = prev_enforce
        else:
            app.config.pop("ENFORCE_TERMS_IN_TESTS", None)
        if prev_ver is not None:
            app.config["CURRENT_TERMS_VERSION"] = prev_ver
        else:
            app.config.pop("CURRENT_TERMS_VERSION", None)

    def test_terms_page_and_links_in_footer_and_registration(self, client, terms_app_env):
        terms_resp = client.get("/terms")
        assert terms_resp.status_code == 200
        terms_html = terms_resp.data.decode("utf-8")
        assert "Terms of Service" in terms_html
        assert "Acceptable Use" in terms_html
        assert "AI-Generated Content Limits" in terms_html
        assert "Account Suspension" in terms_html
        assert "Contact Details" in terms_html

        home_resp = client.get("/")
        assert home_resp.status_code == 200
        assert "/terms" in home_resp.data.decode("utf-8")

        privacy_resp = client.get("/privacy")
        assert privacy_resp.status_code == 200
        assert "/terms" in privacy_resp.data.decode("utf-8")

        reg_resp = client.get("/register")
        assert reg_resp.status_code == 200
        reg_html = reg_resp.data.decode("utf-8")
        assert 'name="accept_terms"' in reg_html
        assert "/terms" in reg_html

    def test_registration_requires_acceptance_and_login_prompts_once_on_version_change(
        self, client, terms_app_env
    ):
        from utils.database import get_user_by_email, verify_user_email

        email = f"tos_{uuid.uuid4().hex[:8]}@campus.edu"
        password = "StrongPassword123!"

        # 1. Missing Terms acceptance is rejected cleanly
        missing_resp = client.post(
            "/register",
            data={"name": "Asha Rao", "email": email, "password": password},
        )
        assert missing_resp.status_code == 400
        assert get_user_by_email(email) is None

        # 2. Accepting Terms registers the account with version & timestamp
        ok_resp = client.post(
            "/register",
            data={
                "name": "Asha Rao",
                "email": email,
                "password": password,
                "accept_terms": "on",
            },
            follow_redirects=False,
        )
        assert ok_resp.status_code == 302
        user = get_user_by_email(email)
        assert user is not None
        assert user["terms_version_accepted"] == "1.0"
        assert user["terms_accepted_at"]
        assert user["verification_token"]
        verify_user_email(user["verification_token"])

        # 3. Normal login works while Terms stay at v1.0
        login_v1 = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert login_v1.status_code == 302
        assert "/terms/accept" not in (login_v1.headers.get("Location") or "")

        client.get("/logout")

        # 4. Terms version bumps to v2.0 -> next login prompts once
        terms_app_env.config["CURRENT_TERMS_VERSION"] = "2.0"
        login_v2 = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert login_v2.status_code == 302
        assert "/terms/accept" in (login_v2.headers.get("Location") or "")

        prompt_page = client.get("/terms/accept")
        assert prompt_page.status_code == 200
        assert "2.0" in prompt_page.data.decode("utf-8")

        # Submitting without checkbox returns 400
        decline_reaccept = client.post("/terms/accept", data={})
        assert decline_reaccept.status_code == 400

        # Accepting v2.0 completes login & persists v2.0
        accept_re = client.post(
            "/terms/accept",
            data={"accept_terms": "1"},
            follow_redirects=False,
        )
        assert accept_re.status_code == 302
        with client.session_transaction() as sess:
            assert sess.get("user_id") == user["id"]

        updated = get_user_by_email(email)
        assert updated["terms_version_accepted"] == "2.0"

        # 5. Subsequent login does NOT prompt again
        client.get("/logout")
        login_again = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert login_again.status_code == 302
        assert "/terms/accept" not in (login_again.headers.get("Location") or "")
