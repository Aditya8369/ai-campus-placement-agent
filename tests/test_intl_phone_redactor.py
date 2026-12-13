"""
Tests for redacting phone numbers with international prefixes before AI processing (Issue #1585).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.intl_phone_redactor import redact_international_phones


def test_redacts_various_international_phone_formats():
    sample = (
        "Contact: +91 98765 43210 | US: +1 (415) 555-2671 | "
        "UK: +44-20-7946-0958 | Alt: 00919876543210"
    )
    res = redact_international_phones(sample)
    assert res["redacted_count"] == 4
    assert "98765" not in res["redacted_text"]
    assert "555-2671" not in res["redacted_text"]
    assert "7946-0958" not in res["redacted_text"]
    assert res["redacted_text"].count("[REDACTED_PHONE]") == 4


def test_preserves_graduation_years_and_cgpa():
    sample = "B.Tech Computer Science 2022-2026 | CGPA: 8.95/10"
    res = redact_international_phones(sample)
    assert res["redacted_count"] == 0
    assert res["redacted_text"] == sample
