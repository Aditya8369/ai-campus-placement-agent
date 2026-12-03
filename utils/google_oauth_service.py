"""
Google OAuth Sign-In Service for Students (#994)
================================================
Implements Authorization Code login with minimal OIDC scopes (`openid email profile`),
domain allowlist enforcement, safe verified-account linking, and zero token persistence.
Uses Python standard library HTTP/URL primitives so tests can mock cleanly with no SDK lock-in.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
MINIMAL_SCOPES = "openid email profile"


def _get_connection() -> sqlite3.Connection:
    """Resolve SQLite connection lazily via utils.database."""
    from utils.database import get_db_connection

    return get_db_connection()


def _get_oauth_setting(name: str, default: str = "") -> str:
    """Read OAuth setting from Flask config, config module, or environment."""
    try:
        from flask import current_app, has_app_context

        if has_app_context() and name in current_app.config:
            val = current_app.config.get(name)
            return str(val).strip() if val is not None else default
    except Exception:
        pass

    env_val = os.getenv(name)
    if env_val is not None:
        return env_val.strip()

    try:
        import config

        if hasattr(config, name):
            val = getattr(config, name)
            return str(val).strip() if val is not None else default
    except Exception:
        pass

    return default


def is_google_oauth_configured() -> bool:
    """Return True when Google OAuth is enabled and client credentials are present."""
    enabled_raw = _get_oauth_setting("GOOGLE_OAUTH_ENABLED", "true").lower()
    if enabled_raw in ("false", "0", "no", "off"):
        return False
    client_id = _get_oauth_setting("GOOGLE_OAUTH_CLIENT_ID")
    client_secret = _get_oauth_setting("GOOGLE_OAUTH_CLIENT_SECRET")
    return bool(client_id and client_secret)


def get_google_client_id() -> str:
    """Return configured Google OAuth Client ID."""
    return _get_oauth_setting("GOOGLE_OAUTH_CLIENT_ID")


def get_google_client_secret() -> str:
    """Return configured Google OAuth Client Secret."""
    return _get_oauth_setting("GOOGLE_OAUTH_CLIENT_SECRET")


def get_configured_redirect_uri(fallback_uri: str) -> str:
    """Return explicit GOOGLE_OAUTH_REDIRECT_URI if configured, otherwise fallback."""
    explicit = _get_oauth_setting("GOOGLE_OAUTH_REDIRECT_URI")
    return explicit or fallback_uri


def build_google_authorize_url(
    redirect_uri: str,
    state: str,
    client_id: Optional[str] = None,
) -> str:
    """Build Google OAuth consent URL requesting minimal `openid email profile` scopes only."""
    cid = client_id or get_google_client_id()
    params = {
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": MINIMAL_SCOPES,
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urllib.parse.urlencode(params)}"


def _http_post_form(url: str, data: Dict[str, str], timeout: float = 10.0) -> Dict[str, Any]:
    """Perform HTTPS form POST returning parsed JSON dictionary."""
    encoded = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=encoded,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def _http_get_json(
    url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 10.0
) -> Dict[str, Any]:
    """Perform HTTPS GET returning parsed JSON dictionary."""
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
    return json.loads(raw)


def exchange_code_for_userinfo(code: str, redirect_uri: str) -> Dict[str, Any]:
    """
    Exchange authorization code for an in-memory access token, fetch userinfo,
    and discard all tokens without returning or persisting them.
    """
    client_id = get_google_client_id()
    client_secret = get_google_client_secret()
    if not client_id or not client_secret:
        raise ValueError("Google OAuth client credentials are not configured.")

    token_payload = _http_post_form(
        GOOGLE_TOKEN_URL,
        {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
    )
    access_token = token_payload.get("access_token")
    if not access_token:
        raise ValueError("Google OAuth token response did not contain access_token.")

    userinfo = _http_get_json(
        GOOGLE_USERINFO_URL,
        headers={"Authorization": f"Bearer {access_token}"},
    )
    # Explicitly drop local token references and return only normalized profile claims
    del access_token
    del token_payload

    return {
        "sub": str(userinfo.get("sub") or "").strip(),
        "email": str(userinfo.get("email") or "").strip().lower(),
        "email_verified": bool(userinfo.get("email_verified", False)),
        "name": str(userinfo.get("name") or "").strip(),
    }


def _check_email_domain_allowed(email: str) -> Tuple[bool, str]:
    """Validate email against ALLOWED_EMAIL_DOMAINS setting."""
    try:
        from utils.email_domain_validator import (
            get_email_domain_error_message,
            is_email_domain_allowed,
        )

        if is_email_domain_allowed(email):
            return True, ""
        return False, get_email_domain_error_message()
    except ImportError:
        raw = os.getenv("ALLOWED_EMAIL_DOMAINS", "").strip()
        if not raw:
            return True, ""
        allowed = [d.strip().lower().lstrip("*@.") for d in raw.split(",") if d.strip()]
        domain = email.rsplit("@", 1)[1].lower() if "@" in email else ""
        for dom in allowed:
            if domain == dom or domain.endswith(f".{dom}"):
                return True, ""
        return False, f"Sign-in is restricted to approved institutional email domains ({', '.join(allowed)})."


def ensure_google_oauth_columns(conn: sqlite3.Connection) -> None:
    """Defensively ensure users table includes auth_provider and google_sub columns."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "auth_provider" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'password'")
    if "google_sub" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_google_sub "
        "ON users (google_sub) WHERE google_sub IS NOT NULL"
    )
    conn.commit()


def _init_student_profile_and_prefs(user_id: str, name: str, email: str) -> None:
    """Initialize profile and email preferences safely for newly provisioned Google users."""
    try:
        from utils.database import (
            save_student_profile,
            update_email_notification_preferences,
        )

        save_student_profile(student_id=user_id, full_name=name, email=email)
        update_email_notification_preferences(
            student_id=user_id, email=email, email_enabled=True
        )
    except Exception as exc:
        logger.debug("Optional student profile/prefs init skipped: %s", exc)


def find_or_provision_google_user(
    userinfo: Dict[str, Any],
) -> Tuple[Optional[Dict[str, Any]], str, Optional[str]]:
    """
    Validate verified Google identity, enforce domain allowlist, safely link an
    existing verified email account, or create a new Google-authenticated account.

    Returns:
        (user_dict_or_none, status_code, error_message_or_none)
        status_code is one of: 'ok', 'created', 'linked', 'unverified_google_email',
        'blocked_domain', 'unverified_existing_account', 'deactivated', 'invalid_userinfo'.
    """
    sub = str(userinfo.get("sub") or "").strip()
    email = str(userinfo.get("email") or "").strip().lower()
    email_verified = bool(userinfo.get("email_verified", False))
    display_name = str(userinfo.get("name") or "").strip()

    if not sub or not email or "@" not in email:
        return None, "invalid_userinfo", "Incomplete Google account details returned."

    if not email_verified:
        return (
            None,
            "unverified_google_email",
            "Your Google account email address must be verified before signing in.",
        )

    domain_ok, domain_err = _check_email_domain_allowed(email)
    if not domain_ok:
        return None, "blocked_domain", domain_err

    if not display_name:
        display_name = email.split("@", 1)[0].replace(".", " ").title()

    conn = _get_connection()
    try:
        ensure_google_oauth_columns(conn)
        cursor = conn.cursor()

        # 1. Existing user already linked by Google subject ID
        row_by_sub = cursor.execute(
            "SELECT * FROM users WHERE google_sub = ?",
            (sub,),
        ).fetchone()
        if row_by_sub is not None:
            user = dict(row_by_sub)
            if user.get("is_active") is not None and not bool(user.get("is_active", 1)):
                return (
                    None,
                    "deactivated",
                    "Your account has been deactivated. Please contact an administrator.",
                )
            return user, "ok", None

        # 2. Existing user matching verified email -> link ONLY if local email is also verified
        row_by_email = cursor.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()
        if row_by_email is not None:
            user = dict(row_by_email)
            if user.get("is_active") is not None and not bool(user.get("is_active", 1)):
                return (
                    None,
                    "deactivated",
                    "Your account has been deactivated. Please contact an administrator.",
                )
            if not bool(user.get("is_verified", 0)):
                return (
                    None,
                    "unverified_existing_account",
                    "An unverified account with this email already exists. Please verify your email first before linking Google Sign-In.",
                )

            existing_provider = (user.get("auth_provider") or "password").strip()
            new_provider = (
                "password+google" if "password" in existing_provider else "google"
            )
            cursor.execute(
                """
                UPDATE users
                SET google_sub = ?, auth_provider = ?
                WHERE id = ?
                """,
                (sub, new_provider, user["id"]),
            )
            conn.commit()
            updated = cursor.execute(
                "SELECT * FROM users WHERE id = ?",
                (user["id"],),
            ).fetchone()
            return dict(updated), "linked", None

        # 3. Provision brand-new student account authenticated via Google (no password)
        new_user_id = str(uuid.uuid4())
        cursor.execute(
            """
            INSERT INTO users (
                id, name, email, password_hash, is_verified, auth_provider, google_sub
            ) VALUES (?, ?, ?, ?, 1, 'google', ?)
            """,
            (new_user_id, display_name, email, "", sub),
        )
        conn.commit()
        created_row = cursor.execute(
            "SELECT * FROM users WHERE id = ?",
            (new_user_id,),
        ).fetchone()
        created_user = dict(created_row)
    finally:
        conn.close()

    _init_student_profile_and_prefs(new_user_id, display_name, email)
    return created_user, "created", None
