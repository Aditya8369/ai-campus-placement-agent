"""LaTeX export helper for structured resume data."""

from __future__ import annotations

from typing import Dict, List

_LATEX_ESCAPES = {
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
}


def escape_latex(text: str) -> str:
    out = text or ""
    for ch, rep in _LATEX_ESCAPES.items():
        out = out.replace(ch, rep)
    return out


def render_resume_latex(name: str, summary: str = "", skills: List[str] | None = None) -> str:
    """Render a minimal compilable LaTeX resume snippet."""
    lines = [
        r"\documentclass{article}",
        r"\begin{document}",
        f"\\section*{{{escape_latex(name)}}}",
    ]
    if summary:
        lines.append(escape_latex(summary))
    if skills:
        lines.append(r"\subsection*{Skills}")
        lines.append(", ".join(escape_latex(s) for s in skills))
    lines.append(r"\end{document}")
    return "\n".join(lines)
