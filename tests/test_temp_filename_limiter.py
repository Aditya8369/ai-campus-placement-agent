"""
Tests for limiting resume filenames before storing temporary uploads (Issue #1579).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.temp_filename_limiter import build_bounded_temp_filename


def test_long_filename_is_bounded_and_preserves_extension():
    huge_name = "a" * 300 + ".pdf"
    bounded = build_bounded_temp_filename(huge_name, max_length=80)
    assert len(bounded) <= 80
    assert bounded.endswith(".pdf")


def test_unsafe_characters_stripped_from_temp_filename():
    bounded = build_bounded_temp_filename("../../my resume (final)!.docx", max_length=80)
    assert "/" not in bounded
    assert "!" not in bounded
    assert bounded.endswith(".docx")
