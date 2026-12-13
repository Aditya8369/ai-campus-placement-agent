"""
Tests for non-ASCII report export filenames (Issue #1589).
"""
import os
import sys
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flask import Flask, make_response
from utils.rfc5987_filename import (
    apply_non_ascii_download_headers,
    build_ascii_fallback,
    build_content_disposition,
)


def test_non_ascii_filename_generates_rfc5987_header():
    name = "résumé_अभिषेक_München.pdf"
    res = build_content_disposition(name)

    assert res["ascii_fallback"].endswith(".pdf")
    assert "filename=" in res["header"]
    assert "filename*=UTF-8''" in res["header"]
    assert urllib.parse.unquote(res["encoded_utf8"]) == "résumé_अभिषेक_München.pdf"


def test_pure_non_ascii_stem_uses_default_ascii_fallback():
    fallback = build_ascii_fallback("履歴書.pdf", default_stem="placement_report")
    assert fallback == "placement_report.pdf"


def test_path_traversal_and_control_chars_stripped():
    res = build_content_disposition("../../secret\x00/日本語_report.md")
    assert "/" not in res["utf8_filename"]
    assert "\x00" not in res["utf8_filename"]
    assert res["ascii_fallback"].endswith(".md")


def test_apply_non_ascii_download_headers_on_flask_response():
    app = Flask(__name__)
    with app.test_request_context("/export"):
        resp = make_response("# Report")
        apply_non_ascii_download_headers(resp, "Babin_résumé.md", "text/markdown; charset=utf-8")
        assert "filename*=UTF-8''" in resp.headers["Content-Disposition"]
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
