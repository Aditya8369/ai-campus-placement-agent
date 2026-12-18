"""Breadcrumb trail builder for inner application pages."""

from __future__ import annotations

from typing import Dict, List


def build_breadcrumbs(current_label: str, parent_label: str = "", parent_url: str = "") -> List[Dict[str, object]]:
    """Build an accessible breadcrumb trail starting from Home."""
    trail: List[Dict[str, object]] = [{"label": "Home", "url": "/", "is_current": False}]
    if parent_label and parent_url:
        trail.append({"label": parent_label, "url": parent_url, "is_current": False})
    trail.append({"label": current_label, "url": None, "is_current": True})
    return trail
