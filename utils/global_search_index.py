"""Global search index across pages, companies, and preparation modules."""

from __future__ import annotations

from typing import Dict, List


SEARCHABLE_ITEMS: List[Dict[str, str]] = [
    {"title": "Resume Analyzer", "category": "Tool", "url": "/"},
    {"title": "Application Tracker", "category": "Tool", "url": "/applications"},
    {"title": "Mock Interview", "category": "Practice", "url": "/interview"},
    {"title": "Coding Practice", "category": "Practice", "url": "/coding-practice"},
    {"title": "Company Profiles", "category": "Explore", "url": "/companies"},
    {"title": "Dashboard", "category": "Overview", "url": "/dashboard"},
]


def search_global_items(query: str, limit: int = 8) -> List[Dict[str, str]]:
    """Filter global searchable items by case-insensitive substring match."""
    q = (query or "").strip().lower()
    if not q:
        return []
    matches = [
        item
        for item in SEARCHABLE_ITEMS
        if q in item["title"].lower() or q in item["category"].lower()
    ]
    return matches[: max(1, int(limit))]
