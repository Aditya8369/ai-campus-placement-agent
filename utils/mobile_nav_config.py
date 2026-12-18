"""Responsive mobile navigation drawer state and ARIA helpers."""

from __future__ import annotations

from typing import Dict


def get_mobile_nav_attributes(is_open: bool) -> Dict[str, str]:
    """Return accessible toggle and drawer attributes for mobile navigation."""
    return {
        "toggle_aria_expanded": "true" if is_open else "false",
        "toggle_aria_controls": "mobile-nav-drawer",
        "drawer_hidden": "false" if is_open else "true",
        "toggle_label": "Close navigation menu" if is_open else "Open navigation menu",
    }
