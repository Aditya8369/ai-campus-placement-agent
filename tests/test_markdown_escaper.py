"""
Tests for escaping candidate-provided text in generated Markdown reports (Issue #1588).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.markdown_escaper import (
    escape_markdown_inline,
    escape_markdown_table_cell,
    render_safe_markdown_report,
)


def test_escape_markdown_inline_neutralizes_injections():
    malicious = "# Fake Heading [Click](javascript:alert(1)) <script>evil()</script>"
    escaped = escape_markdown_inline(malicious)
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
    assert escaped.startswith("\\#")
    assert "\\[Click\\]" in escaped


def test_escape_markdown_table_cell_handles_pipes_and_newlines():
    cell = "Python | SQL\nLine 2"
    escaped = escape_markdown_table_cell(cell)
    assert "\\|" in escaped
    assert "\n" not in escaped


def test_render_safe_markdown_report_escapes_all_user_fields():
    md = render_safe_markdown_report(
        candidate_name="Alice *Admin*",
        target_role="SWE <img src=x>",
        ats_score=88,
        notes="## Injected Section",
        skills=[{"name": "C++ | Rust", "status": "Matched"}],
    )
    assert "Alice \\*Admin\\*" in md
    assert "&lt;img src=x&gt;" in md
    assert "\\#\\# Injected Section" in md
    assert "| C\\+\\+ \\| Rust | Matched |" in md
