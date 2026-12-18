"""Core homepage navigation link definitions and visibility checks.

Ensures key student workflows (Resume Analyzer, Dashboard, Applications,
Companies, Mock Interview, Coding Practice) are exposed on the homepage
navigation bar.
"""

from __future__ import annotations

from typing import Dict, List


CORE_HOMEPAGE_NAV_LINKS: List[Dict[str, str]] = [
    {"label": "Resume Analyzer", "url": "/", "id": "nav-analyzer"},
    {"label": "Dashboard", "url": "/dashboard", "id": "nav-dashboard"},
    {"label": "Applications", "url": "/applications", "id": "nav-applications"},
    {"label": "Companies", "url": "/companies", "id": "nav-companies"},
    {"label": "Mock Interview", "url": "/interview", "id": "nav-interview"},
    {"label": "Coding Practice", "url": "/coding-practice", "id": "nav-coding"},
]


def get_homepage_nav_links(is_authenticated: bool = True) -> List[Dict[str, str]]:
    """Return ordered homepage navigation links for authenticated or guest users."""
    links = list(CORE_HOMEPAGE_NAV_LINKS)
    if not is_authenticated:
        links.append({"label": "Sign In", "url": "/login", "id": "nav-login"})
    return links
