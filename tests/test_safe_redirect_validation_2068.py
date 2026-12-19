"""Unit, route-wiring, and HTTP integration tests for Safe Redirect Validation (#2068)."""

import ast
import pathlib
import sys
import unittest
from urllib.parse import quote

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.safe_return_url import (  # noqa: E402
    DEFAULT_FALLBACK_URL,
    HOME_FALLBACK_URL,
    get_safe_redirect_target,
    is_safe_local_return_url,
    resolve_post_renewal_redirect,
    resolve_user_redirect,
)

try:
    import flask  # noqa: F401
    from werkzeug.security import generate_password_hash  # noqa: F401

    _HAS_FLASK = True
except ImportError:
    _HAS_FLASK = False


class TestSafeRedirectHelper(unittest.TestCase):
    """Test safe and malicious redirect values against the shared helper."""

    SAFE_RELATIVE_URLS = [
        "/",
        "/dashboard",
        "/profile",
        "/applications?stage=interview",
        "/applications?stage=offer&sort=desc#top",
        "/company/acme-corp?tab=roles",
        "/companies?search=Software%20Engineer",
        "/dashboard?ref=/previous",
    ]

    MALICIOUS_OR_INVALID_URLS = [
        # Empty / non-target
        "",
        "   ",
        None,
        # Absolute URLs (external and explicit host)
        "https://evil.com",
        "http://evil.com/phish",
        "HTTPS://evil.com/login",
        "http://localhost:5000/dashboard",
        "https://127.0.0.1/profile",
        "ftp://evil.com/resource",
        "https:evil.com",
        "http:evil.com",
        # Dangerous schemes
        "javascript:alert(1)",
        "JAVASCRIPT:alert('xss')",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        # Protocol-relative and multi-slash URLs
        "//evil.com",
        "//evil.com/login",
        "///evil.com",
        "////evil.com/path",
        "//user@evil.com/phish",
        "  //evil.com",
        "/%2fevil.com",
        "/%2F/evil.com",
        "/%252fevil.com",
        # Backslash tricks (raw and percent-encoded)
        "\\evil.com",
        "\\\\evil.com\\share",
        "/\\evil.com",
        "\\/evil.com",
        "https:\\\\evil.com",
        "/foo\\..\\evil.com",
        "/%5cevil.com",
        "/%5Cevil.com",
        "/%255cevil.com",
        # Control-character and whitespace obfuscation
        "\t//evil.com",
        "\nhttps://evil.com",
        "/\tevil.com",
        "/dashboard\r\nLocation: https://evil.com",
        "/\x00/evil.com",
        # Bare host/path without leading slash
        "evil.com/login",
        "dashboard",
    ]

    def test_accepts_safe_relative_paths(self):
        for target in self.SAFE_RELATIVE_URLS:
            with self.subTest(target=target):
                self.assertTrue(is_safe_local_return_url(target))
                self.assertEqual(get_safe_redirect_target(target), target)

    def test_trims_outer_whitespace_on_safe_relative_paths(self):
        self.assertTrue(is_safe_local_return_url("  /dashboard?tab=skills  "))
        self.assertEqual(
            get_safe_redirect_target("  /dashboard?tab=skills  "),
            "/dashboard?tab=skills",
        )

    def test_rejects_malicious_urls_and_replaces_with_home_page(self):
        for target in self.MALICIOUS_OR_INVALID_URLS:
            with self.subTest(target=target):
                self.assertFalse(is_safe_local_return_url(target))
                self.assertEqual(get_safe_redirect_target(target), HOME_FALLBACK_URL)
                self.assertEqual(
                    resolve_post_renewal_redirect(target),
                    DEFAULT_FALLBACK_URL,
                )

    def test_resolve_user_redirect_never_falls_through_after_malicious_input(self):
        # Malicious explicit `next` must replace with home page ("/"), not fallback URL
        resolved = resolve_user_redirect(
            "https://evil.com/phish",
            "/profile",
            default_url="/account/sessions",
        )
        self.assertEqual(resolved, "/")

        resolved_backslash = resolve_user_redirect(
            "/\\evil.com",
            None,
            default_url="/account/sessions",
        )
        self.assertEqual(resolved_backslash, "/")

        # Blank explicit `next` + malicious Referer -> replaced by home page ("/")
        resolved_ref = resolve_user_redirect(
            "",
            "//evil.com",
            default_url="/account/sessions",
        )
        self.assertEqual(resolved_ref, "/")

        # All blank/missing -> uses route's internal default
        resolved_default = resolve_user_redirect(
            None,
            "   ",
            default_url="/account/sessions",
        )
        self.assertEqual(resolved_default, "/account/sessions")

        # Valid explicit `next` overrides referrer and default
        resolved_valid = resolve_user_redirect(
            "/profile",
            "https://evil.com",
            default_url="/account/sessions",
        )
        self.assertEqual(resolved_valid, "/profile")


class TestRoutesUseSharedSafeRedirectHelper(unittest.TestCase):
    """Static verification that every user-input redirect route uses safe_return_url."""

    def test_auth_api_and_init_routes_import_and_use_shared_helper(self):
        for rel_path in ("routes/auth.py", "routes/api.py", "routes/__init__.py"):
            source = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn("safe_return_url", source, f"{rel_path} must use utils.safe_return_url")

        # Verify routes/auth.py no longer uses ad-hoc startswith('//') checks on `next_page`/`next_url`
        auth_src = (REPO_ROOT / "routes/auth.py").read_text(encoding="utf-8")
        self.assertNotIn('next_page.startswith("/")', auth_src)
        self.assertNotIn('next_url.startswith("/")', auth_src)

    def test_no_raw_request_referrer_redirects_in_routes(self):
        routes_dir = REPO_ROOT / "routes"
        for py_file in sorted(routes_dir.glob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "redirect"
                    and node.args
                ):
                    arg_src = ast.unparse(node.args[0])
                    if "referrer" in arg_src:
                        self.assertIn(
                            "get_safe_redirect_target",
                            arg_src,
                            f"Unvalidated referrer redirect in {py_file.name}:{node.lineno}: {arg_src}",
                        )


@unittest.skipUnless(_HAS_FLASK, "Flask and Werkzeug required for HTTP route redirect tests")
class TestFlaskRouteRedirectSecurity(unittest.TestCase):
    """End-to-end Flask test client verification of login, logout, session, and language flows."""

    @classmethod
    def setUpClass(cls):
        import os
        import tempfile
        from unittest.mock import patch
        import config
        from routes import create_app
        from utils.database import create_user, init_db
        from utils.migrations import run_database_migrations
        from werkzeug.security import generate_password_hash

        cls._tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(cls._tmpdir.name, "redirect_test.db")
        report_dir = os.path.join(cls._tmpdir.name, "reports")
        os.makedirs(report_dir, exist_ok=True)
        cls._db_patch = patch.object(config, "DATABASE_PATH", db_path)
        cls._rep_patch = patch.object(config, "REPORT_FOLDER", report_dir)
        cls._db_patch.start()
        cls._rep_patch.start()
        init_db()
        run_database_migrations()

        cls.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": db_path,
                "WTF_CSRF_ENABLED": False,
                "RATE_LIMIT_ENABLED": False,
                "TESTING_BYPASS_VERIFICATION": True,
                "SECRET_KEY": "test-secret-key-for-safe-redirect-validation-2068",
            }
        )
        cls.email = "redirect_tester@example.edu"
        cls.password = "StrongPass!2068"
        cls.user = create_user(
            "redirect_tester_1",
            "Redirect Tester",
            cls.email,
            generate_password_hash(cls.password),
        )
        with cls.app.app_context():
            from db.connection import get_connection
            from utils.terms_service import get_current_terms_version

            with get_connection(db_path) as conn:
                conn.execute(
                    "UPDATE users SET is_verified = 1, terms_version_accepted = ? WHERE email = ?",
                    (get_current_terms_version(), cls.email),
                )
                conn.commit()

    @classmethod
    def tearDownClass(cls):
        cls._rep_patch.stop()
        cls._db_patch.stop()
        cls._tmpdir.cleanup()

    def test_login_accepts_safe_relative_next_and_blocks_malicious_next(self):
        client = self.app.test_client()

        # Safe relative path is honored
        resp_safe = client.post(
            "/login?next=/profile",
            data={"email": self.email, "password": self.password},
            follow_redirects=False,
        )
        self.assertEqual(resp_safe.status_code, 302)
        self.assertTrue(resp_safe.headers["Location"].endswith("/profile"))

        # Malicious values in query or form are rejected and replaced with "/"
        for bad in (
            "https://evil.com/phish",
            "//evil.com",
            "/\\evil.com",
            "\\\\evil.com",
            "/%5cevil.com",
        ):
            client.get("/logout", follow_redirects=False)
            resp_q = client.post(
                f"/login?next={quote(bad, safe='')}",
                data={"email": self.email, "password": self.password},
                follow_redirects=False,
            )
            self.assertEqual(resp_q.status_code, 302)
            self.assertNotIn("evil.com", resp_q.headers.get("Location", ""))
            self.assertTrue(resp_q.headers["Location"].endswith("/"))

            client.get("/logout", follow_redirects=False)
            resp_f = client.post(
                "/login",
                data={"email": self.email, "password": self.password, "next": bad},
                follow_redirects=False,
            )
            self.assertEqual(resp_f.status_code, 302)
            self.assertNotIn("evil.com", resp_f.headers.get("Location", ""))
            self.assertTrue(resp_f.headers["Location"].endswith("/"))

    def test_login_get_does_not_echo_malicious_next_hidden_input(self):
        client = self.app.test_client()
        resp = client.get("/login?next=https://evil.com/phish")
        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertNotIn("evil.com", body)

        resp_safe = client.get("/login?next=/applications")
        self.assertEqual(resp_safe.status_code, 200)
        self.assertIn('value="/applications"', resp_safe.get_data(as_text=True))

    def test_logout_expired_strips_unsafe_next_and_preserves_safe_next(self):
        client = self.app.test_client()
        bad_resp = client.get("/logout?expired=1&next=//evil.com", follow_redirects=False)
        self.assertEqual(bad_resp.status_code, 302)
        self.assertNotIn("evil.com", bad_resp.headers.get("Location", ""))

        good_resp = client.get("/logout?expired=1&next=/profile", follow_redirects=False)
        self.assertEqual(good_resp.status_code, 302)
        self.assertIn("next=%2Fprofile", good_resp.headers.get("Location", ""))

    def test_set_language_rejects_external_referrer(self):
        client = self.app.test_client()
        resp = client.get(
            "/set-language/hi",
            headers={"Referer": "https://evil.com/phish"},
            follow_redirects=False,
        )
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn("evil.com", resp.headers.get("Location", ""))
        self.assertTrue(resp.headers["Location"].endswith("/"))

    def test_account_sessions_and_password_forms_reject_malicious_next(self):
        client = self.app.test_client()
        client.post("/login", data={"email": self.email, "password": self.password})

        resp_revoke_others = client.post(
            "/account/sessions/revoke-others",
            data={"next": "https://evil.com/steal"},
            follow_redirects=False,
        )
        self.assertEqual(resp_revoke_others.status_code, 302)
        self.assertNotIn("evil.com", resp_revoke_others.headers.get("Location", ""))
        self.assertTrue(resp_revoke_others.headers["Location"].endswith("/"))

        resp_pw = client.post(
            "/account/change-password",
            data={
                "current_password": "wrong",
                "new_password": "AnotherStrongPassword!99",
                "confirm_password": "AnotherStrongPassword!99",
                "next": "/\\evil.com",
            },
            follow_redirects=False,
        )
        self.assertEqual(resp_pw.status_code, 302)
        self.assertNotIn("evil.com", resp_pw.headers.get("Location", ""))
        self.assertTrue(resp_pw.headers["Location"].endswith("/"))


if __name__ == "__main__":
    unittest.main()
