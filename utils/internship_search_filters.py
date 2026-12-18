"""Internship search filtering by role, location, remote mode, and min stipend."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional


def filter_internships(
    internships: Iterable[Dict[str, Any]],
    role_query: str = "",
    location: str = "",
    remote_only: bool = False,
    min_stipend: int = 0,
) -> List[Dict[str, Any]]:
    """Filter internship listings safely by multiple criteria."""
    q = (role_query or "").strip().lower()
    loc = (location or "").strip().lower()
    results: List[Dict[str, Any]] = []

    for item in internships or []:
        if q and q not in str(item.get("role", "")).lower():
            continue
        if loc and loc not in str(item.get("location", "")).lower():
            continue
        if remote_only and not bool(item.get("remote", False)):
            continue
        if int(item.get("stipend", 0)) < int(min_stipend):
            continue
        results.append(dict(item))
    return results
