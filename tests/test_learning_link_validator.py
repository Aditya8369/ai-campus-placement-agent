"""
Tests for validating generated learning-resource links before displaying (Issue #1577).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.learning_link_validator import filter_learning_resources


def test_filters_unsafe_and_localhost_learning_links():
    resources = [
        {"title": "Official Python Docs", "url": "https://docs.python.org/3/"},
        {"title": "XSS Link", "url": "javascript:alert(1)"},
        {"title": "Local Server", "url": "http://localhost:8080/internal"},
    ]
    res = filter_learning_resources(resources)
    assert res["valid_count"] == 1
    assert res["rejected_count"] == 2
    assert res["valid_resources"][0]["title"] == "Official Python Docs"
