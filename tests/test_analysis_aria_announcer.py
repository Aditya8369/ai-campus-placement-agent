"""
Tests for screen-reader analysis progress announcer (Issue #1599).
"""
import os


def test_analysis_aria_announcer_module_exists():
    js_path = os.path.join(
        os.path.dirname(__file__), "..", "static", "js", "modules", "analysis_aria_announcer.js"
    )
    assert os.path.exists(js_path)
    content = open(js_path, encoding="utf-8").read()
    assert "createAnalysisAnnouncer" in content
    assert "aria-live" in content
    assert "assertive" in content
    assert "polite" in content
