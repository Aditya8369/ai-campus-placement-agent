"""Tests for Host-header validation, trusted proxy configuration, and safe external URLs (#1142)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow standalone pure-helper verification in minimal environments without python-dotenv.
if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("werkzeug") is not None

from utils.proxy_security import (  # noqa: E402
    build_external_url,
    extract_host_and_port,
    get_client_ip,
    get_configured_base_url,
    is_host_allowed,
    parse_allowed_hosts,
    should_enforce_host_validation,
    validate_request_host,
)


class TestProxySecurityHelpers(unittest.TestCase):
    """Unit tests covering Host parsing, allowlist checks, IP extraction, and external URLs."""

    def test_vercel_deployment_domains_are_added_to_allowed_hosts(self) -> None:
        import config

        hosts = config._configured_allowed_hosts(
            {
                "VERCEL": "1",
                "ALLOWED_HOSTS": "custom.example.edu",
                "VERCEL_URL": "deployment.vercel.app",
                "VERCEL_BRANCH_URL": "main.vercel.app",
                "VERCEL_PROJECT_PRODUCTION_URL": "app.example.edu",
            }
        )
        self.assertEqual(
            parse_allowed_hosts(hosts),
            [
                "custom.example.edu",
                "deployment.vercel.app",
                "main.vercel.app",
                "app.example.edu",
            ],
        )

    def test_proxy_settings_are_available_in_config_namespace(self) -> None:
        import config

        for setting in (
            "TRUSTED_PROXY_COUNT",
            "TRUSTED_PROXY_FOR",
            "TRUSTED_PROXY_PROTO",
            "TRUSTED_PROXY_HOST",
            "TRUSTED_PROXY_PREFIX",
        ):
            self.assertTrue(hasattr(config.Config, setting))
            self.assertIsInstance(getattr(config.Config, setting), (int, str, type(None)))

    def test_host_parsing_and_allowlist_matching(self) -> None:
        self.assertEqual(extract_host_and_port("Campus.Example.EDU."), ("campus.example.edu", None))
        self.assertEqual(extract_host_and_port("campus.example.edu:8443"), ("campus.example.edu", "8443"))
        self.assertEqual(extract_host_and_port("[::1]:5000"), ("::1", "5000"))
        self.assertIsNone(extract_host_and_port(""))
        self.assertIsNone(extract_host_and_port("good.com@evil.com"))
        self.assertIsNone(extract_host_and_port("good.com, evil.com"))
        self.assertIsNone(extract_host_and_port("bad host"))

        allowed = parse_allowed_hosts("campus.example.edu, .portal.edu, localhost:5000")
        self.assertTrue(is_host_allowed("campus.example.edu", allowed))
        self.assertTrue(is_host_allowed("campus.example.edu:443", allowed))
        self.assertTrue(is_host_allowed("sub.portal.edu", allowed))
        self.assertTrue(is_host_allowed("localhost:5000", allowed))
        self.assertFalse(is_host_allowed("localhost:8000", allowed))
        self.assertFalse(is_host_allowed("evil-portal.edu", allowed))
        self.assertFalse(is_host_allowed("attacker.example.com", allowed))

    def test_validate_request_host_production_vs_development(self) -> None:
        req_bad = SimpleNamespace(headers={"Host": "attacker.evil"})
        req_good = SimpleNamespace(headers={"Host": "campus.example.edu"})

        prod_cfg = {"APP_ENV": "production", "TESTING": False, "ALLOWED_HOSTS": "campus.example.edu"}
        self.assertTrue(should_enforce_host_validation(prod_cfg))
        ok_bad, _ = validate_request_host(req_bad, prod_cfg)
        self.assertFalse(ok_bad)
        ok_good, _ = validate_request_host(req_good, prod_cfg)
        self.assertTrue(ok_good)

        empty_prod_cfg = {"APP_ENV": "production", "TESTING": False, "ALLOWED_HOSTS": ""}
        ok_empty, _ = validate_request_host(req_good, empty_prod_cfg)
        self.assertFalse(ok_empty)

        dev_cfg = {"APP_ENV": "development", "TESTING": False, "ALLOWED_HOSTS": ""}
        self.assertFalse(should_enforce_host_validation(dev_cfg))
        ok_dev, _ = validate_request_host(req_bad, dev_cfg)
        self.assertTrue(ok_dev)

    def test_get_client_ip_respects_trusted_proxy_hops(self) -> None:
        spoofed_req = SimpleNamespace(
            remote_addr="203.0.113.50",
            environ={},
            headers={
                "X-Forwarded-For": "198.51.100.99, 10.0.0.5",
                "X-Real-IP": "198.51.100.99",
            },
        )

        # 0 trusted proxies -> ignore all forwarded headers, keep TCP peer IP.
        self.assertEqual(
            get_client_ip(spoofed_req, {"TRUSTED_PROXY_COUNT": 0, "TRUSTED_PROXY_FOR": 0}),
            "203.0.113.50",
        )

        # 1 trusted proxy -> rightmost hop (10.0.0.5) is the peer that connected to the 1 proxy,
        # never the attacker-supplied leftmost value (198.51.100.99).
        self.assertEqual(
            get_client_ip(spoofed_req, {"TRUSTED_PROXY_COUNT": 1, "TRUSTED_PROXY_FOR": 1}),
            "10.0.0.5",
        )

        # 2 trusted proxies (e.g. CDN/ALB + Nginx) -> 2nd hop from right.
        two_proxy_req = SimpleNamespace(
            remote_addr="10.0.0.10",
            environ={},
            headers={"X-Forwarded-For": "1.1.1.1, 198.51.100.42, 10.0.0.5"},
        )
        self.assertEqual(
            get_client_ip(two_proxy_req, {"TRUSTED_PROXY_COUNT": 2, "TRUSTED_PROXY_FOR": 2}),
            "198.51.100.42",
        )

    def test_configured_base_url_builds_reset_and_email_links(self) -> None:
        cfg = {"APP_BASE_URL": "https://placements.campus.edu/"}
        self.assertEqual(get_configured_base_url(cfg), "https://placements.campus.edu")
        self.assertEqual(
            build_external_url("/reset-password/abc123", cfg),
            "https://placements.campus.edu/reset-password/abc123",
        )


@unittest.skipUnless(HAS_FLASK, "Flask/Werkzeug required for WSGI & endpoint integration tests")
class TestProxyHostFlaskIntegration(unittest.TestCase):
    """End-to-end Flask/ProxyFix integration tests for Host rejection, IPs, schemes, and emails."""

    def _build_app(self, tmp_path: Path, overrides: dict):
        import config
        from routes import create_app

        db_path = tmp_path / "proxy_test.db"
        cfg = {
            "DATABASE_PATH": str(db_path),
            "WTF_CSRF_ENABLED": False,
            **overrides,
        }
        with patch.object(config, "DATABASE_PATH", str(db_path)):
            return create_app(cfg)

    def test_unknown_host_rejected_in_production_and_allowed_host_accepted(self) -> None:
        import config

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "proxy_test.db"
            app = self._build_app(
                Path(tmp_dir),
                {
                    "APP_ENV": "production",
                    "TESTING": False,
                    "ALLOWED_HOSTS": "placements.campus.edu",
                },
            )
            client = app.test_client()

            bad_html = client.get("/healthz", headers={"Host": "evil.attacker.com"})
            self.assertEqual(bad_html.status_code, 400)

            bad_api = client.get("/api/health", headers={"Host": "evil.attacker.com"})
            self.assertEqual(bad_api.status_code, 400)
            self.assertEqual(bad_api.get_json().get("error"), "invalid_host")

            with patch.object(config, "DATABASE_PATH", str(db_path)):
                good_resp = client.get("/login", headers={"Host": "placements.campus.edu"})
                self.assertEqual(good_resp.status_code, 200)

    def test_proxy_fix_client_ip_and_scheme_honor_explicit_hop_count(self) -> None:
        from flask import request as flask_request
        from utils.rate_limiter import limiter

        with tempfile.TemporaryDirectory() as tmp_dir:
            untrusted_app = self._build_app(
                Path(tmp_dir),
                {"TESTING": True, "TRUSTED_PROXY_COUNT": 0},
            )

            @untrusted_app.route("/_test/proxy-inspect")
            def inspect_untrusted():
                return {"ip": limiter.get_client_ip(), "scheme": flask_request.scheme}

            res_untrusted = untrusted_app.test_client().get(
                "/_test/proxy-inspect",
                environ_base={"REMOTE_ADDR": "192.0.2.10"},
                headers={"X-Forwarded-For": "198.51.100.7", "X-Forwarded-Proto": "https"},
            ).get_json()
            self.assertEqual(res_untrusted["ip"], "192.0.2.10")
            self.assertEqual(res_untrusted["scheme"], "http")

            trusted_app = self._build_app(
                Path(tmp_dir),
                {"TESTING": True, "TRUSTED_PROXY_COUNT": 1},
            )

            @trusted_app.route("/_test/proxy-inspect")
            def inspect_trusted():
                return {"ip": limiter.get_client_ip(), "scheme": flask_request.scheme}

            res_trusted = trusted_app.test_client().get(
                "/_test/proxy-inspect",
                environ_base={"REMOTE_ADDR": "10.0.0.2"},
                headers={"X-Forwarded-For": "8.8.8.8, 203.0.113.44", "X-Forwarded-Proto": "https"},
            ).get_json()
            # ProxyFix(x_for=1) takes rightmost client IP (203.0.113.44), ignoring spoofed 8.8.8.8.
            self.assertEqual(res_trusted["ip"], "203.0.113.44")
            self.assertEqual(res_trusted["scheme"], "https")

    def test_password_reset_email_uses_configured_base_url_not_host_header(self) -> None:
        import config
        from routes import auth as auth_routes
        from utils.database import create_user
        from utils.rate_limiter import limiter

        limiter.reset()
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = Path(tmp_dir) / "proxy_test.db"
            app = self._build_app(
                Path(tmp_dir),
                {
                    "TESTING": True,
                    "APP_BASE_URL": "https://placements.campus.edu",
                    "BASE_URL": "https://placements.campus.edu",
                },
            )
            with patch.object(config, "DATABASE_PATH", str(db_path)):
                created = create_user("usr-priya-1", "Priya", "priya@campus.edu", "pbkdf2:sha256:dummy")
                self.assertTrue(created)

                sent_links = []

                def fake_send_reset(recipient_email, reset_url, student_name):
                    sent_links.append(reset_url)
                    return True

                with patch.object(auth_routes.email_service, "send_password_reset_email", side_effect=fake_send_reset):
                    resp = app.test_client().post(
                        "/forgot-password",
                        data={"email": "priya@campus.edu"},
                        headers={
                            "Host": "attacker.evil.com",
                            "X-Forwarded-Host": "attacker.evil.com",
                        },
                    )
                self.assertIn(resp.status_code, (200, 302))
                self.assertEqual(len(sent_links), 1)
                self.assertTrue(sent_links[0].startswith("https://placements.campus.edu/reset-password/"))
                self.assertNotIn("attacker.evil.com", sent_links[0])


if __name__ == "__main__":
    unittest.main()
