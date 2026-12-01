"""
Tests for Content-Security-Policy-Report-Only Header, Ingestion Endpoint, and Admin View (#928)
====================================================================================================
Covers:
1. Presence & stricter directives of Content-Security-Policy-Report-Only header.
2. Valid CSP report ingestion (legacy csp-report, Reporting API v1 array, and direct JSON).
3. Compact de-duplication / grouped counting by (directive, blocked_host).
4. Strict size limiting (HTTP 413) and IP-based rate limiting (HTTP 429).
5. Malformed report rejection (HTTP 400).
6. Strict privacy guarantee: no query strings, paths, credentials, or user identifiers stored.
7. Admin page & API authorization, grouped summary rendering, filtering, and clear action.
"""

import json
import sqlite3
from unittest.mock import patch

import pytest

import config
from app import app
from db.migrations import init_db
from utils.csp_report_service import (
    CSPReportTooLargeError,
    CSPReportValidationError,
    build_csp_report_only_header,
    extract_blocked_host,
    normalize_directive,
    parse_csp_report_payload,
)


@pytest.fixture
def isolated_csp_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "csp_test.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    init_db(db_file)
    app.config["TESTING"] = True
    return db_file


@pytest.fixture
def client(isolated_csp_db):
    with app.test_client() as test_client:
        yield test_client


class TestCSPReportOnlyHeader:
    """Validates candidate Content-Security-Policy-Report-Only response headers."""

    def test_report_only_header_present_and_stricter_than_enforced_csp(self, client):
        res = client.get("/")
        assert res.status_code == 200

        enforced = res.headers.get("Content-Security-Policy", "")
        report_only = res.headers.get("Content-Security-Policy-Report-Only", "")

        assert "default-src 'self'" in enforced
        assert "default-src 'self'" in report_only
        assert "report-uri /api/csp-report" in report_only
        assert "object-src 'none'" in report_only
        assert "base-uri 'self'" in report_only
        assert "form-action 'self'" in report_only

        # Stricter candidate omits unsafe-inline and unsafe-eval from script-src
        script_part = [p for p in report_only.split(";") if p.strip().startswith("script-src")][0]
        assert "'unsafe-inline'" not in script_part
        assert "'unsafe-eval'" not in script_part

        style_part = [p for p in report_only.split(";") if p.strip().startswith("style-src")][0]
        assert "'unsafe-inline'" not in style_part

    def test_report_only_header_includes_captcha_when_enabled(self):
        header = build_csp_report_only_header(
            report_uri="/api/csp-report",
            captcha_provider="turnstile",
            captcha_enabled=True,
        )
        assert "https://challenges.cloudflare.com" in header
        assert "report-uri /api/csp-report" in header


class TestSanitizationUnit:
    """Unit tests for directive normalization, host extraction, and payload parsing."""

    def test_extract_blocked_host_strips_queries_paths_fragments_and_credentials(self):
        assert extract_blocked_host(
            "https://alice:SecretPass@cdn.evil.example:8443/assets/app.js?token=abc&user_id=42#top"
        ) == "cdn.evil.example:8443"
        assert extract_blocked_host("http://analytics.bad.org/pixel.gif?uid=999") == "analytics.bad.org"
        assert extract_blocked_host("data:text/javascript;base64,YWxlcnQoMSk=") == "data"
        assert extract_blocked_host("blob:https://site.edu/123e4567-e89b-12d3") == "blob"
        assert extract_blocked_host("inline") == "inline"
        assert extract_blocked_host("'unsafe-eval'") == "unsafe-eval"
        assert extract_blocked_host("") == "unknown"

    def test_normalize_directive(self):
        assert normalize_directive("script-src 'self' https://cdn.jsdelivr.net") == "script-src"
        assert normalize_directive("STYLE-SRC-ELEM") == "style-src-elem"
        assert normalize_directive("script-src; DROP TABLE users") is None
        assert normalize_directive("") is None
        assert normalize_directive(None) is None

    def test_parse_rejects_oversized_and_malformed(self):
        with patch.object(config, "CSP_REPORT_MAX_BYTES", 512):
            with pytest.raises(CSPReportTooLargeError):
                parse_csp_report_payload(b'{"csp-report": {"violated-directive": "script-src", "blocked-uri": "' + b"a" * 600 + b'"}}')

        with pytest.raises(CSPReportValidationError):
            parse_csp_report_payload(b"")
        with pytest.raises(CSPReportValidationError):
            parse_csp_report_payload(b"{invalid json")
        with pytest.raises(CSPReportValidationError):
            parse_csp_report_payload(b'{"csp-report": {"blocked-uri": "https://evil.com"}}')
        with pytest.raises(CSPReportValidationError):
            parse_csp_report_payload(b"[]")


class TestCSPReportEndpointAndAdminView:
    """Integration tests for /api/csp-report ingestion, rate limits, privacy, and admin view."""

    def test_valid_reports_grouped_and_deduplicated(self, client, isolated_csp_db):
        payload_1 = {
            "csp-report": {
                "document-uri": "https://campus.edu/dashboard?student_id=user_99&token=secret123",
                "referrer": "https://campus.edu/login?next=/dashboard&uid=88",
                "violated-directive": "script-src 'self' https://cdn.jsdelivr.net",
                "effective-directive": "script-src",
                "blocked-uri": "https://tracker.thirdparty.com/sdk.js?user=alice&key=xyz#hash",
                "source-file": "https://campus.edu/app.js",
                "script-sample": "console.log('secret')",
            }
        }
        # Send twice from legacy application/csp-report content type
        for _ in range(2):
            res = client.post(
                "/api/csp-report",
                data=json.dumps(payload_1),
                content_type="application/csp-report",
            )
            assert res.status_code == 202
            body = res.get_json()
            assert body["success"] is True
            assert body["recorded"] == 1

        # Send Reporting API v1 batch report
        batch_payload = [
            {
                "type": "csp-violation",
                "body": {
                    "effectiveDirective": "style-src-attr",
                    "blockedURL": "inline",
                    "documentURL": "https://campus.edu/profile?session=secret",
                },
            }
        ]
        res_batch = client.post(
            "/api/csp-report",
            data=json.dumps(batch_payload),
            content_type="application/reports+json",
        )
        assert res_batch.status_code == 202

        # Verify stored rows are grouped, compact, and stripped of query strings & PII
        conn = sqlite3.connect(isolated_csp_db)
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute("SELECT * FROM csp_violation_summaries ORDER BY hit_count DESC").fetchall()]
        conn.close()

        assert len(rows) == 2
        assert rows[0]["directive"] == "script-src"
        assert rows[0]["blocked_host"] == "tracker.thirdparty.com"
        assert rows[0]["hit_count"] == 2

        assert rows[1]["directive"] == "style-src-attr"
        assert rows[1]["blocked_host"] == "inline"
        assert rows[1]["hit_count"] == 1

        # Confirm zero query strings or user identifiers appear anywhere in stored table
        serialized = json.dumps(rows)
        for forbidden in ("?", "token=", "secret123", "student_id", "user_99", "alice", "sdk.js", "dashboard"):
            assert forbidden not in serialized

    def test_oversized_report_returns_413(self, client, monkeypatch):
        monkeypatch.setattr(config, "CSP_REPORT_MAX_BYTES", 512)
        oversized = json.dumps({
            "csp-report": {
                "effective-directive": "script-src",
                "blocked-uri": "https://cdn.example.com/" + ("x" * 1024),
            }
        })
        res = client.post("/api/csp-report", data=oversized, content_type="application/csp-report")
        assert res.status_code == 413
        assert res.get_json()["success"] is False

    def test_malformed_reports_return_400(self, client):
        # 1. Invalid JSON
        res1 = client.post("/api/csp-report", data="{not-json", content_type="application/csp-report")
        assert res1.status_code == 400

        # 2. Missing directive
        res2 = client.post(
            "/api/csp-report",
            data=json.dumps({"csp-report": {"blocked-uri": "https://evil.com/a.js"}}),
            content_type="application/json",
        )
        assert res2.status_code == 400

        # 3. Empty body
        res3 = client.post("/api/csp-report", data="", content_type="application/csp-report")
        assert res3.status_code == 400

    def test_rate_limiting_enforced_on_csp_report_endpoint(self, client, monkeypatch):
        from utils.rate_limiter import limiter
        limiter.reset()
        monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
        monkeypatch.setattr(config, "RATE_LIMIT_ENABLED", True)
        monkeypatch.setitem(config.RATE_LIMITS, "csp_report", "2/minute")
        monkeypatch.setattr(config, "RATE_LIMIT_CSP_REPORT", "2/minute")

        report = json.dumps({
            "csp-report": {
                "effective-directive": "img-src",
                "blocked-uri": "https://img.example.org/pic.png",
            }
        })
        assert client.post("/api/csp-report", data=report, content_type="application/csp-report").status_code == 202
        assert client.post("/api/csp-report", data=report, content_type="application/csp-report").status_code == 202
        res3 = client.post("/api/csp-report", data=report, content_type="application/csp-report")
        assert res3.status_code == 429

    def test_admin_page_requires_auth_and_shows_grouped_counts(self, client):
        # Unauthorized access blocked
        assert client.get("/admin/csp-violations").status_code == 403
        assert client.get("/api/admin/csp-violations").status_code == 403
        assert client.post("/api/admin/csp-violations/clear").status_code == 403

        # Seed two distinct violations (3 hits total)
        r1 = json.dumps({"csp-report": {"effective-directive": "script-src", "blocked-uri": "https://bad1.example/a.js?x=1"}})
        r2 = json.dumps({"csp-report": {"effective-directive": "img-src", "blocked-uri": "https://bad2.example/b.png?y=2"}})
        assert client.post("/api/csp-report", data=r1, content_type="application/csp-report").status_code == 202
        assert client.post("/api/csp-report", data=r1, content_type="application/csp-report").status_code == 202
        assert client.post("/api/csp-report", data=r2, content_type="application/csp-report").status_code == 202

        headers = {"X-Admin-Key": config.ADMIN_SECRET_KEY}

        # Admin HTML page renders grouped counts
        html_res = client.get("/admin/csp-violations", headers=headers)
        assert html_res.status_code == 200
        html = html_res.get_data(as_text=True)
        assert "bad1.example" in html
        assert "bad2.example" in html
        assert "script-src" in html
        assert "img-src" in html

        # Admin JSON API returns grouped summary + directive filter
        api_res = client.get("/api/admin/csp-violations", headers=headers)
        assert api_res.status_code == 200
        data = api_res.get_json()
        assert data["total_hits"] == 3
        assert data["unique_rules"] == 2
        assert data["summaries"][0]["blocked_host"] == "bad1.example"
        assert data["summaries"][0]["hit_count"] == 2

        filtered = client.get("/api/admin/csp-violations?directive=img-src", headers=headers).get_json()
        assert len(filtered["summaries"]) == 1
        assert filtered["summaries"][0]["blocked_host"] == "bad2.example"

        # Clear summary
        clear_res = client.post("/api/admin/csp-violations/clear", headers=headers)
        assert clear_res.status_code == 200
        assert clear_res.get_json()["deleted"] == 2
        after_clear = client.get("/api/admin/csp-violations", headers=headers).get_json()
        assert after_clear["total_hits"] == 0
