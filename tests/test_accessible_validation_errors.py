"""
Tests for making validation errors identifiable without color alone (Issue #1600).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.accessible_validation_errors import (
    format_accessible_field_error,
    format_validation_summary,
)


def test_field_error_includes_icon_text_prefix_and_aria_attributes():
    err = format_accessible_field_error("email", "Please enter a valid email address.")
    assert err["display_text"].startswith("Error:")
    assert err["icon"] == "alert-circle"
    assert err["input_attributes"]["aria-invalid"] == "true"
    assert err["input_attributes"]["aria-describedby"] == "email-error"
    assert err["error_attributes"]["role"] == "alert"


def test_validation_summary_counts_errors():
    summary = format_validation_summary({"company": "Required", "deadline": "Must be in future"})
    assert summary["has_errors"] is True
    assert summary["error_count"] == 2
    assert "2 validation error" in summary["summary_heading"]
