"""
Markdown Candidate Text Escaper (utils/markdown_escaper.py)
===========================================================
Escapes candidate-provided text (names, resume snippets, notes, table cells)
before interpolating into generated Markdown reports so untrusted characters
cannot inject headings, links, HTML tags, or break table columns (#1588).
"""

import re
from typing import Any, Dict, List, Optional

_MD_SPECIAL_RE = re.compile(r"([\\`*_{}\[\]()#+\-.!|>])")


def escape_markdown_inline(text: Any) -> str:
    """Escapes Markdown formatting characters and strips raw HTML angle brackets."""
    if text is None:
        return ""
    raw = str(text)
    raw = raw.replace("<", "&lt;").replace(">", "&gt;")
    return _MD_SPECIAL_RE.sub(r"\\\1", raw)


def escape_markdown_table_cell(text: Any) -> str:
    """Escapes a value for safe placement inside a Markdown table cell."""
    escaped = escape_markdown_inline(text)
    return " ".join(escaped.splitlines()).strip()


def render_safe_markdown_report(
    candidate_name: str,
    target_role: str,
    ats_score: int,
    notes: str = "",
    skills: Optional[List[Dict[str, str]]] = None,
) -> str:
    """
    Renders a Markdown placement report where all candidate-supplied fields
    are safely escaped.
    """
    safe_name = escape_markdown_inline(candidate_name)
    safe_role = escape_markdown_inline(target_role)
    safe_notes = escape_markdown_inline(notes)

    lines: List[str] = [
        "# Placement Analysis Report",
        "",
        f"- **Candidate**: {safe_name}",
        f"- **Target Role**: {safe_role}",
        f"- **ATS Score**: {int(ats_score)}/100",
        "",
    ]

    if safe_notes:
        lines.extend(["## Candidate Notes", "", safe_notes, ""])

    if skills:
        lines.extend(["## Skills", "", "| Skill | Status |", "| --- | --- |"])
        for item in skills:
            s_name = escape_markdown_table_cell(item.get("name", ""))
            s_status = escape_markdown_table_cell(item.get("status", ""))
            lines.append(f"| {s_name} | {s_status} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
