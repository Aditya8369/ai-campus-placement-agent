"""
Tests for safe cache headers on pages displaying personal analysis data (Issue #1582).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from flask import Flask, make_response
from utils.analysis_cache_headers import (
    requires_private_no_store,
    set_personal_analysis_cache_headers,
)


def test_personal_analysis_pages_get_no_store_headers():
    app = Flask(__name__)
    for path in ("/analysis/123", "/history", "/reports/r1", "/dashboard"):
        assert requires_private_no_store(path) is True
        with app.test_request_context(path):
            resp = make_response("personal analysis")
            set_personal_analysis_cache_headers(resp, path)
            assert "no-store" in resp.headers["Cache-Control"]
            assert "private" in resp.headers["Cache-Control"]
            assert resp.headers["Pragma"] == "no-cache"
            assert resp.headers["Expires"] == "0"
