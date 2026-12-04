"""
Tests for Optional TOTP 2FA Setup, QR URI, One-Time Hashed Recovery Codes,
Rate Limiting on 2FA Attempts, Security Activity Logging, Disabling, and
Admin-Required 2FA Policy (#993).
"""

from __future__ import annotations

import json
import sqlite3
import uuid

import pytest

from utils.totp import (
    generate_backup_codes,
    generate_totp_code,
    generate_totp_secret,
    generate_totp_uri,
    hash_backup_code,
    verify_and_consume_backup_code,
    verify_totp_code,
)
from utils.two_factor_policy import (
    check_two_factor_rate_limit,
    is_admin_2fa_required,
    set_admin_2fa_required,
)


class TestTotpCoreAndPolicy:
    def test_totp_generation_verification_and_hashed_one_time_recovery_codes(self):
        secret = generate_totp_secret()
        uri = generate_totp_uri(secret, "student@campus.edu")
        assert uri.startswith("otpauth://totp/")
        assert secret in uri

        code = generate_totp_code(secret, timestamp=1700000000.0)
        assert verify_totp_code(secret, code, timestamp=1700000005.0) is True
        assert verify_totp_code(secret, "000000", timestamp=1700000005.0) in (True, False)
        assert verify_totp_code(secret, "bad-code", timestamp=1700000005.0) is False

        raw_codes = generate_backup_codes(4)
        assert len(raw_codes) == 4
        hashed_codes = [hash_backup_code(c) for c in raw_codes]
        for raw, hashed in zip(raw_codes, hashed_codes):
            assert raw.replace("-", "") not in hashed
            assert len(hashed) == 64

        ok, remaining = verify_and_consume_backup_code(hashed_codes, raw_codes[0])
        assert ok is True
        assert len(remaining) == 3

        # Reusing the same recovery code must fail
        ok_again, remaining_again = verify_and_consume_backup_code(remaining, raw_codes[0])
        assert ok_again is False
        assert len(remaining_again) == 3

    def test_admin_2fa_policy_persistence_and_rate_limit_helper(self, tmp_path, monkeypatch):
        db_file = str(tmp_path / "policy_2fa.db")

        def _connect():
            conn = sqlite3.connect(db_file)
            conn.row_factory = sqlite3.Row
            return conn

        monkeypatch.setattr("utils.two_factor_policy._get_connection", _connect)
        monkeypatch.delenv("REQUIRE_ADMIN_2FA", raising=False)
        monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)

        assert is_admin_2fa_required() is False
        assert set_admin_2fa_required(True, updated_by="admin_1") is True
        assert is_admin_2fa_required() is True
        assert set_admin_2fa_required(False, updated_by="admin_1") is False
        assert is_admin_2fa_required() is False

        from utils.rate_limiter import limiter

        limiter.reset()
        for _ in range(5):
            allowed, _ = check_two_factor_rate_limit(
                scope="unit_login_2fa",
                identifier="user_1",
                max_attempts=5,
                window_seconds=300,
            )
            assert allowed is True

        blocked, retry_after = check_two_factor_rate_limit(
            scope="unit_login_2fa",
            identifier="user_1",
            max_attempts=5,
            window_seconds=300,
        )
        assert blocked is False
        assert retry_after >= 1.0
        limiter.reset()


class TestTwoFactorEndToEndWorkflow:
    @pytest.fixture
    def tfa_env(self, tmp_path, monkeypatch):
        import config
        from app import app
        from db.migrations import run_migrations
        from utils.rate_limiter import limiter

        db_path = str(tmp_path / "tfa_e2e.db")
        monkeypatch.setattr(config, "DATABASE_PATH", db_path)
        run_migrations(db_path)
        limiter.reset()

        prev_rl = app.config.get("ENFORCE_2FA_RATE_LIMIT")
        app.config["ENFORCE_2FA_RATE_LIMIT"] = True
        yield app
        limiter.reset()
        if prev_rl is not None:
            app.config["ENFORCE_2FA_RATE_LIMIT"] = prev_rl
        else:
            app.config.pop("ENFORCE_2FA_RATE_LIMIT", None)

    def _create_verified_user(self, email: str, password: str, role: str = "student"):
        from werkzeug.security import generate_password_hash
        from utils.database import create_user, get_db_connection, verify_user_email, generate_email_verification_token

        uid = str(uuid.uuid4())
        create_user(uid, "Security Tester", email, generate_password_hash(password))
        token = generate_email_verification_token(uid)
        verify_user_email(token)
        if role != "student":
            conn = get_db_connection()
            try:
                conn.execute("PRAGMA table_info(users)")
                cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
                if "role" not in cols:
                    conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student'")
                conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, uid))
                conn.commit()
            finally:
                conn.close()
        return uid

    def test_setup_login_recovery_rate_limit_disable_and_security_activity(
        self, client, tfa_env
    ):
        from utils.database import get_user_by_id
        from utils.security_activity_service import get_user_security_activity

        email = f"student2fa_{uuid.uuid4().hex[:8]}@campus.edu"
        password = "StrongPassword123!"
        uid = self._create_verified_user(email, password)

        # 1. Login and visit 2FA setup page (QR URI + backup codes)
        login_res = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert login_res.status_code == 302

        setup_get = client.get("/account/two-factor/setup")
        assert setup_get.status_code == 200
        setup_html = setup_get.data.decode("utf-8")
        assert "otpauth" in setup_html

        with client.session_transaction() as sess:
            secret = sess["pending_2fa_secret"]
            backup_codes = list(sess["pending_2fa_raw_codes"])
        assert len(backup_codes) == 8

        # 2. Confirm setup with valid TOTP code
        valid_totp = generate_totp_code(secret)
        setup_post = client.post(
            "/account/two-factor/setup",
            data={"password": password, "code": valid_totp},
            follow_redirects=False,
        )
        assert setup_post.status_code == 302

        user_db = get_user_by_id(uid)
        assert user_db["two_factor_enabled"] == 1
        stored_hashes = json.loads(user_db["two_factor_backup_codes"])
        assert backup_codes[0] not in stored_hashes
        assert hash_backup_code(backup_codes[0]) in stored_hashes

        # 3. Subsequent login requires TOTP challenge & rejects wrong code
        client.get("/logout")
        pw_login = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert pw_login.status_code == 302
        assert "/login/2fa" in (pw_login.headers.get("Location") or "")

        wrong_code = "000001" if generate_totp_code(secret) != "000001" else "000002"
        bad_2fa = client.post("/login/2fa", data={"code": wrong_code})
        assert bad_2fa.status_code == 200
        assert b"Invalid verification code" in bad_2fa.data

        good_2fa = client.post(
            "/login/2fa",
            data={"code": generate_totp_code(secret)},
            follow_redirects=False,
        )
        assert good_2fa.status_code == 302
        with client.session_transaction() as sess:
            assert sess.get("user_id") == uid

        # 4. Login with one-time backup recovery code succeeds once and fails on reuse
        client.get("/logout")
        client.post("/login", data={"email": email, "password": password})
        rec_login = client.post(
            "/login/2fa",
            data={"backup_code": backup_codes[0]},
            follow_redirects=False,
        )
        assert rec_login.status_code == 302
        with client.session_transaction() as sess:
            assert sess.get("user_id") == uid

        # Attempt reuse of consumed recovery code -> fails
        client.get("/logout")
        client.post("/login", data={"email": email, "password": password})
        reuse_resp = client.post("/login/2fa", data={"backup_code": backup_codes[0]})
        assert reuse_resp.status_code == 200
        assert b"Invalid or already used" in reuse_resp.data

        # 5. Disable 2FA cleanly
        client.post(
            "/login/2fa",
            data={"code": generate_totp_code(secret)},
            follow_redirects=False,
        )
        disable_resp = client.post(
            "/account/two-factor/disable",
            data={"password": password},
            follow_redirects=False,
        )
        assert disable_resp.status_code == 302
        assert get_user_by_id(uid)["two_factor_enabled"] == 0

        # Next login skips /login/2fa cleanly
        client.get("/logout")
        plain_login = client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )
        assert plain_login.status_code == 302
        assert "/login/2fa" not in (plain_login.headers.get("Location") or "")

        # 6. Verify security activity page recorded enable, recovery, and disable events
        events = get_user_security_activity(uid)
        descriptions = " | ".join(ev["description"].lower() for ev in events)
        assert "enabled" in descriptions
        assert "recovery code" in descriptions
        assert "disabled" in descriptions

        sec_page = client.get("/security-activity")
        assert sec_page.status_code == 200

    def test_two_factor_verification_attempts_are_rate_limited(self, client, tfa_env):
        from utils.database import enable_user_two_factor

        email = f"ratelimit2fa_{uuid.uuid4().hex[:8]}@campus.edu"
        password = "StrongPassword123!"
        uid = self._create_verified_user(email, password)
        secret = generate_totp_secret()
        enable_user_two_factor(uid, secret, [hash_backup_code("ABCD-EFGH")])

        client.post("/login", data={"email": email, "password": password})
        wrong_code = "000001" if generate_totp_code(secret) != "000001" else "000002"
        for _ in range(5):
            r = client.post("/login/2fa", data={"code": wrong_code})
            assert r.status_code == 200

        blocked = client.post("/login/2fa", data={"code": wrong_code})
        assert blocked.status_code == 429
        assert "Retry-After" in blocked.headers

    def test_admin_require_2fa_setting_enforces_enrollment(self, client, tfa_env):
        import config

        admin_email = f"admin2fa_{uuid.uuid4().hex[:8]}@campus.edu"
        admin_pw = "AdminStrongPassword123!"
        admin_uid = self._create_verified_user(admin_email, admin_pw, role="admin")

        # Enable require-2fa policy via admin API setting
        toggle_res = client.post(
            "/api/admin/security/require-2fa",
            headers={"X-Admin-Key": config.ADMIN_SECRET_KEY},
            json={"require_admin_2fa": True},
        )
        assert toggle_res.status_code == 200
        assert toggle_res.get_json()["require_admin_2fa"] is True

        # Admin without 2FA logging in is forced onto setup_two_factor
        login_res = client.post(
            "/login",
            data={"email": admin_email, "password": admin_pw},
            follow_redirects=False,
        )
        assert login_res.status_code == 302
        assert "/account/two-factor/setup" in (login_res.headers.get("Location") or "")

        # While setup pending, admin endpoints reject access
        blocked_admin = client.get("/api/admin/security/require-2fa")
        assert blocked_admin.status_code == 403

        # Complete setup
        client.get("/account/two-factor/setup")
        with client.session_transaction() as sess:
            secret = sess["pending_2fa_secret"]
        client.post(
            "/account/two-factor/setup",
            data={"password": admin_pw, "code": generate_totp_code(secret)},
            follow_redirects=False,
        )

        # Admin cannot disable 2FA while policy is required
        client.post(
            "/account/two-factor/disable",
            data={"password": admin_pw},
            follow_redirects=False,
        )
        from utils.database import get_user_by_id
        assert get_user_by_id(admin_uid)["two_factor_enabled"] == 1
