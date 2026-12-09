"""
Tests for API request and response size limits (Issue #1269).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.api_size_limits import check_request_size, check_response_size


def test_oversized_request_rejected_with_413_and_guidance():
    res = check_request_size(content_length_bytes=2048, max_bytes=1024)
    assert res["allowed"] is False
    assert res["status_code"] == 413
    assert "reduce" in res["error"].lower()


def test_oversized_response_detected():
    res = check_response_size(b"x" * 2048, max_bytes=1024)
    assert res["allowed"] is False
    assert "pagination" in res["error"].lower()


def test_within_limits_allowed():
    assert check_request_size(512, max_bytes=1024)["allowed"] is True
    assert check_response_size(b"ok", max_bytes=1024)["allowed"] is True
