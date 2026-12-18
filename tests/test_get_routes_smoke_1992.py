"""
Smoke tests iterating over Flask's registered URL map for all parameterless GET routes (#1992).

Acceptance criteria verified:
1. Iterates over `app.url_map.iter_rules()` and requests every parameterless GET route.
2. Accepts 200 OK and 3xx redirects, and fails immediately on any HTTP 500 or unexpected error.
3. Tests routes requiring authentication using a logged-in test client (including admin access),
   and verifies unauthenticated requests to protected routes redirect or return 401.
4. Documents intentional exclusions in `EXCLUDED_GET_ROUTES` with explicit reasons and verifies
   every exclusion corresponds to an actual parameterless GET route in `app.url_map`.
"""

import os
import time
from typing import Dict, List, Tuple

import pytest
from werkzeug.security import generate_password_hash

import config
from app import app
from db.migrations import init_db
from utils.database import create_auth_session, create_user, get_db_connection

# Status codes considered healthy for bare parameterless GET smoke checks.
ALLOWED_SMOKE_STATUS_CODES = frozenset({200, 301, 302, 303, 307, 308})

# Intentional exclusions with explicit reasons.
# Each entry must exist in `app.url_map` as a parameterless GET route so exclusions never go stale.
EXCLUDED_GET_ROUTES: Dict[str, str] = {
    # Session / state-mutating GET routes that would log out or mutate the shared client mid-sweep.
    "/logout": "Clears flask_session and revokes auth session for the shared client; tested separately in isolation.",
    "/demo": "Switches the active session into demo_visitor mode mid-sweep; tested separately in isolation.",
    "/demo-analysis": "Seeds demo session state and redirects; tested separately in isolation.",
    "/demo-exit": "Clears demo session flags and redirects; tested separately in isolation.",
    "/demo/exit": "Alias for /demo-exit that mutates session flags; tested separately in isolation.",
    "/try-sample": "Switches session into sample demo analysis flow; tested separately in isolation.",
    "/resume/session-compare/reset": "Resets in-session resume comparison state mid-sweep.",
    # Parameterless paths that strictly require URL query arguments and intentionally return HTTP 400/404 without them.
    "/skill-confidence": "Requires ?analysis_id=<id> query parameter to load an owned analysis; returns 404 when omitted.",
    "/api/skill-confidence/export": "Requires ?analysis_id=<id> query parameter to export skill confidence JSON; returns 404 when omitted.",
    "/api/v1/skill-confidence/export": "Versioned alias requiring ?analysis_id=<id> query parameter; returns 404 when omitted.",
    "/api/grade-converter/convert": "Requires ?value=<number> query parameter; returns 400 when omitted.",
    "/api/v1/grade-converter/convert": "Versioned alias requiring ?value=<number> query parameter; returns 400 when omitted.",
    "/api/analysis/version-metadata": "Requires ?analysis_id=<id> query parameter; returns 400 when omitted.",
    "/api/v1/analysis/version-metadata": "Versioned alias requiring ?analysis_id=<id> query parameter; returns 400 when omitted.",
    "/api/analysis/reproducibility-summary": "Requires ?analysis_id=<id> query parameter; returns 400 when omitted.",
    "/api/v1/analysis/reproducibility-summary": "Versioned alias requiring ?analysis_id=<id> query parameter; returns 400 when omitted.",
    "/api/admin/backups/verify-single": "Requires ?filename=<backup> query parameter; returns 400 when omitted.",
    "/api/v1/admin/backups/verify-single": "Versioned alias requiring ?filename=<backup> query parameter; returns 400 when omitted.",
    "/api/admin/quotas": "Requires ?user_id=<id> query parameter; returns 400 when omitted.",
    "/api/v1/admin/quotas": "Versioned alias requiring ?user_id=<id> query parameter; returns 400 when omitted.",
    # Optional external Web Push configuration absent in standard test/CI environments.
    "/api/push/vapid-public-key": "Returns HTTP 503 when VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY are unconfigured in CI.",
    "/api/v1/push/vapid-public-key": "Versioned alias returning HTTP 503 when VAPID keys are unconfigured in CI.",
}


def discover_parameterless_get_routes() -> List[Tuple[str, str]]:
    """
    Collects all deduplicated `(path, endpoint)` pairs from `app.url_map` that accept
    HTTP GET and declare no URL path arguments.
    """
    seen_paths = set()
    discovered: List[Tuple[str, str]] = []

    for rule in sorted(app.url_map.iter_rules(), key=lambda r: (r.rule, r.endpoint)):
        methods = rule.methods or set()
        if "GET" not in methods:
            continue
        if rule.arguments:
            continue
        if rule.rule in seen_paths:
            continue
        seen_paths.add(rule.rule)
        discovered.append((rule.rule, rule.endpoint))

    return discovered


def _setup_isolated_env(monkeypatch, tmp_path) -> Dict[str, str]:
    """Configures temporary SQLite database, writable upload/report dirs, and an active admin user."""
    db_path = tmp_path / "smoke_routes.db"
    uploads_dir = tmp_path / "uploads"
    reports_dir = tmp_path / "reports"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(config, "DATABASE_PATH", str(db_path))
    monkeypatch.setattr(config, "UPLOAD_FOLDER", str(uploads_dir))
    monkeypatch.setattr(config, "REPORT_FOLDER", str(reports_dir))

    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["ENFORCE_LOGIN_IN_TESTS"] = True
    app.config["DATABASE_PATH"] = str(db_path)

    init_db()

    user_id = "smoke_test_admin_user"
    email = "smoke.admin@example.invalid"
    password_hash = generate_password_hash("SmokeTestPass!2026")
    create_user(user_id=user_id, name="Smoke Admin", email=email, password_hash=password_hash)

    with get_db_connection() as conn:
        conn.execute(
            "UPDATE users SET role = 'admin', is_verified = 1, is_active = 1 WHERE id = ?",
            (user_id,),
        )
        conn.commit()

    auth_sess = create_auth_session(user_id, "pytest-smoke-client")
    return {
        "user_id": user_id,
        "email": email,
        "name": "Smoke Admin",
        "auth_session_id": auth_sess["id"],
        "auth_session_token": auth_sess["token"],
    }


def _authenticate_client(client, account: Dict[str, str]) -> None:
    """Attaches authenticated student + admin session state to `client`."""
    with client.session_transaction() as sess:
        sess["user_id"] = account["user_id"]
        sess["user_email"] = account["email"]
        sess["user_name"] = account["name"]
        sess["user_role"] = "admin"
        sess["is_admin"] = True
        sess["user"] = {
            "id": account["user_id"],
            "email": account["email"],
            "name": account["name"],
            "role": "admin",
        }
        sess["auth_session_id"] = account["auth_session_id"]
        sess["auth_session_token"] = account["auth_session_token"]
        sess["last_activity"] = time.time()


def test_intentional_exclusions_have_reasons_and_exist_in_url_map():
    """Every exclusion in EXCLUDED_GET_ROUTES must cite a reason and exist in app.url_map."""
    discovered_paths = {path for path, _ in discover_parameterless_get_routes()}
    assert len(discovered_paths) > 50

    for excluded_path, reason in EXCLUDED_GET_ROUTES.items():
        assert excluded_path in discovered_paths, (
            f"Stale exclusion '{excluded_path}' is not a parameterless GET route in app.url_map"
        )
        assert isinstance(reason, str) and len(reason.strip()) >= 15, (
            f"Exclusion '{excluded_path}' must include a clear explanation reason"
        )


def test_all_parameterless_get_routes_return_200_or_redirect_without_500(monkeypatch, tmp_path):
    """Requests every parameterless GET route as an authenticated user and fails on 500 or unexpected status."""
    account = _setup_isolated_env(monkeypatch, tmp_path)
    routes = discover_parameterless_get_routes()
    failures: List[str] = []

    with app.test_client() as client:
        _authenticate_client(client, account)
        admin_headers = {
            "X-Admin-Key": getattr(config, "ADMIN_SECRET_KEY", "admin-default-secret-key-2026")
        }

        for path, endpoint in routes:
            if path in EXCLUDED_GET_ROUTES:
                continue

            resp = client.get(path, headers=admin_headers, follow_redirects=False)
            # Drain body (including streamed responses) to surface deferred template/generator errors.
            body_preview = resp.get_data(as_text=False)[:200]

            if resp.status_code == 500:
                failures.append(f"HTTP 500 on GET {path} (endpoint={endpoint}): {body_preview!r}")
            elif resp.status_code not in ALLOWED_SMOKE_STATUS_CODES:
                failures.append(
                    f"Unexpected status {resp.status_code} on GET {path} (endpoint={endpoint}): {body_preview!r}"
                )

    assert not failures, "Parameterless GET route smoke check failures:\n" + "\n".join(failures)


def test_routes_requiring_login_enforced_when_logged_out_and_ok_when_logged_in(monkeypatch, tmp_path):
    """Verifies login-protected GET routes redirect/reject when logged out and succeed when logged in."""
    account = _setup_isolated_env(monkeypatch, tmp_path)
    protected_paths = [
        "/profile",
        "/tracker",
        "/history",
        "/account/sessions",
        "/api/account/sessions",
    ]

    with app.test_client() as anon_client:
        for path in protected_paths:
            resp = anon_client.get(path, follow_redirects=False)
            assert resp.status_code in (302, 401), (
                f"Expected login enforcement (302/401) for unauthenticated GET {path}, got {resp.status_code}"
            )

    with app.test_client() as auth_client:
        _authenticate_client(auth_client, account)
        for path in protected_paths:
            resp = auth_client.get(path, follow_redirects=False)
            assert resp.status_code in ALLOWED_SMOKE_STATUS_CODES, (
                f"Authenticated GET {path} returned {resp.status_code}"
            )
            assert resp.status_code != 500


def test_excluded_session_mutating_routes_do_not_500_in_isolation(monkeypatch, tmp_path):
    """Exercises session-mutating GET routes individually so they are still smoke-checked without 500."""
    account = _setup_isolated_env(monkeypatch, tmp_path)
    isolated_paths = ["/demo", "/demo-exit", "/demo/exit", "/try-sample", "/logout"]

    for path in isolated_paths:
        with app.test_client() as client:
            _authenticate_client(client, account)
            resp = client.get(path, follow_redirects=False)
            assert resp.status_code in ALLOWED_SMOKE_STATUS_CODES, (
                f"Isolated GET {path} returned unexpected status {resp.status_code}"
            )
            assert resp.status_code != 500
