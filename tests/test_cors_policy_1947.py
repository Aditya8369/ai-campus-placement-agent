"""Tests for Issue #1947: explicit CORS allowed-origins policy on API routes."""

import unittest
from pathlib import Path
from types import SimpleNamespace

from utils.cors_service import (
    DEFAULT_CORS_ALLOW_HEADERS,
    DEFAULT_CORS_ALLOW_METHODS,
    apply_cors_headers,
    build_cors_headers,
    is_origin_allowed,
    normalize_origin,
    parse_allowed_origins,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class _FakeHeaders(dict):
    """Case-preserving dict mimic with `.get`/`.pop` like Werkzeug Headers."""


def _make_request(path, method="GET", origin=None, request_method_header=None, scheme="https", host="api.campus.edu"):
    headers = {}
    if origin is not None:
        headers["Origin"] = origin
    if request_method_header is not None:
        headers["Access-Control-Request-Method"] = request_method_header
    return SimpleNamespace(
        path=path,
        method=method,
        headers=headers,
        scheme=scheme,
        host=host,
    )


def _make_response(initial_headers=None):
    return SimpleNamespace(headers=_FakeHeaders(initial_headers or {}))


class TestCorsPolicy(unittest.TestCase):
    def test_origin_normalization_and_parsing(self):
        self.assertEqual(normalize_origin("HTTPS://Portal.Example.EDU/"), "https://portal.example.edu")
        self.assertEqual(normalize_origin("https://portal.example.edu:443"), "https://portal.example.edu")
        self.assertEqual(normalize_origin("http://localhost:3000"), "http://localhost:3000")
        self.assertIsNone(normalize_origin("null"))
        self.assertIsNone(normalize_origin("javascript:alert(1)"))
        self.assertIsNone(normalize_origin("https://evil.com/path"))
        self.assertIsNone(normalize_origin("https://user@evil.com"))

        parsed = parse_allowed_origins(
            "https://Portal.Example.edu/, http://localhost:3000 , invalid-origin, https://portal.example.edu"
        )
        self.assertEqual(parsed, ["https://portal.example.edu", "http://localhost:3000"])

    def test_default_same_origin_only_allows_same_origin_and_denies_cross_origin(self):
        # Same-origin permitted when CORS_ALLOWED_ORIGINS is empty
        self.assertEqual(
            is_origin_allowed(
                "https://api.campus.edu",
                allowed_origins="",
                request_scheme="https",
                request_host="api.campus.edu",
            ),
            "https://api.campus.edu",
        )
        # Different origin denied by default
        self.assertIsNone(
            is_origin_allowed(
                "https://evil.example",
                allowed_origins="",
                request_scheme="https",
                request_host="api.campus.edu",
            )
        )

    def test_allowed_origin_receives_cors_headers_on_api_route(self):
        resp = _make_response({"Vary": "Accept-Encoding"})
        req = _make_request("/api/analysis/123", method="GET", origin="https://portal.example.edu")

        apply_cors_headers(resp, req, allowed_origins="https://portal.example.edu, http://localhost:3000")

        self.assertEqual(resp.headers["Access-Control-Allow-Origin"], "https://portal.example.edu")
        self.assertEqual(resp.headers["Access-Control-Allow-Credentials"], "true")
        self.assertEqual(resp.headers["Access-Control-Expose-Headers"], "X-Request-ID")
        self.assertEqual(resp.headers["Vary"], "Accept-Encoding, Origin")
        self.assertNotIn("Access-Control-Allow-Methods", resp.headers)

    def test_denied_origin_receives_no_cors_headers(self):
        resp = _make_response({"Access-Control-Allow-Origin": "https://stale.example"})
        req = _make_request("/api/analysis/123", method="POST", origin="https://untrusted.example")

        apply_cors_headers(resp, req, allowed_origins="https://portal.example.edu")

        for h in list(resp.headers.keys()):
            self.assertFalse(h.startswith("Access-Control-"), f"Unexpected header {h}")
        self.assertNotIn("Vary", resp.headers)

    def test_scheme_and_port_mismatch_denied(self):
        self.assertEqual(
            build_cors_headers(
                path="/api/status",
                method="GET",
                origin="http://portal.example.edu",
                allowed_origins="https://portal.example.edu",
                request_scheme="https",
                request_host="api.campus.edu",
            ),
            {},
        )
        self.assertEqual(
            build_cors_headers(
                path="/api/status",
                method="GET",
                origin="http://localhost:5173",
                allowed_origins="http://localhost:3000",
                request_scheme="http",
                request_host="localhost:5000",
            ),
            {},
        )

    def test_non_api_routes_never_receive_cors_headers(self):
        resp = _make_response()
        req = _make_request("/dashboard/123", method="GET", origin="https://portal.example.edu")

        apply_cors_headers(resp, req, allowed_origins="https://portal.example.edu")

        self.assertEqual(resp.headers, {})

    def test_preflight_allowed_and_denied_requests(self):
        # Allowed preflight
        allowed_resp = _make_response()
        allowed_req = _make_request(
            "/api/applications",
            method="OPTIONS",
            origin="http://localhost:3000",
            request_method_header="POST",
        )
        apply_cors_headers(allowed_resp, allowed_req, allowed_origins="http://localhost:3000")

        self.assertEqual(allowed_resp.headers["Access-Control-Allow-Origin"], "http://localhost:3000")
        self.assertEqual(allowed_resp.headers["Access-Control-Allow-Methods"], DEFAULT_CORS_ALLOW_METHODS)
        self.assertEqual(allowed_resp.headers["Access-Control-Allow-Headers"], DEFAULT_CORS_ALLOW_HEADERS)
        self.assertEqual(allowed_resp.headers["Access-Control-Allow-Credentials"], "true")
        self.assertEqual(allowed_resp.headers["Access-Control-Max-Age"], "600")
        self.assertEqual(allowed_resp.headers["Vary"], "Origin")

        # Denied preflight receives no CORS headers
        denied_resp = _make_response()
        denied_req = _make_request(
            "/api/applications",
            method="OPTIONS",
            origin="https://evil.example",
            request_method_header="POST",
        )
        apply_cors_headers(denied_resp, denied_req, allowed_origins="http://localhost:3000")
        self.assertEqual(denied_resp.headers, {})

    def test_config_env_example_and_routes_wiring(self):
        config_src = (REPO_ROOT / "config.py").read_text(encoding="utf-8")
        env_example_src = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        routes_init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")

        self.assertIn('CORS_ALLOWED_ORIGINS = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()', config_src)
        self.assertIn("CORS_ALLOWED_ORIGINS=", env_example_src)
        self.assertIn("same-origin only", env_example_src.lower())
        self.assertIn("handle_api_cors_preflight", routes_init_src)
        self.assertIn("apply_cors_headers", routes_init_src)
        self.assertIn('app.config["CORS_ALLOWED_ORIGINS"]', routes_init_src)


if __name__ == "__main__":
    unittest.main()
