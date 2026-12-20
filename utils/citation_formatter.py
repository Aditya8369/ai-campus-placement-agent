"""Structured publication and project citation formatter."""

from __future__ import annotations


def format_citation(authors: str, title: str, venue: str, year: int, *, style: str = "apa") -> str:
    """Format a publication or project citation in APA or IEEE style."""
    s = (style or "apa").strip().lower()
    if s == "ieee":
        return f'{authors}, "{title}," {venue}, {year}.'
    return f"{authors} ({year}). {title}. {venue}."
