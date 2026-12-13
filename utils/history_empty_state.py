"""
Analysis History Empty & Error State Helper (utils/history_empty_state.py)
==========================================================================
Distinguishes between a genuinely empty analysis history ("no analyses yet"),
a filtered-out empty result ("no matches for filter"), and a backend/database
load failure ("unable to load history right now") so students always see
a clear, actionable empty state instead of a blank screen (#1595).
"""

from typing import Any, Callable, Dict, List, Optional


def load_history_with_state(
    fetch_fn: Callable[[], List[Dict[str, Any]]],
    has_active_filters: bool = False,
) -> Dict[str, Any]:
    """
    Executes `fetch_fn()` and returns both the items and an explicit UI state
    descriptor (`ready`, `empty_no_records`, `empty_filtered`, or `load_error`).
    """
    try:
        records = fetch_fn()
    except Exception:
        return {
            "success": False,
            "state": "load_error",
            "items": [],
            "empty_state": {
                "title": "Unable to load your analysis history",
                "description": (
                    "We ran into a temporary problem retrieving your past analyses. "
                    "Your saved reports are safe—please try refreshing in a moment."
                ),
                "icon": "alert-triangle",
                "primary_action": {"label": "Retry Loading", "action": "retry"},
                "secondary_action": {"label": "Start New Analysis", "url": "/analyze"},
            },
        }

    if not records:
        if has_active_filters:
            return {
                "success": True,
                "state": "empty_filtered",
                "items": [],
                "empty_state": {
                    "title": "No analyses match your current filters",
                    "description": "Try clearing your search or date filters to view all saved reports.",
                    "icon": "filter",
                    "primary_action": {"label": "Clear Filters", "action": "clear_filters"},
                    "secondary_action": None,
                },
            }

        return {
            "success": True,
            "state": "empty_no_records",
            "items": [],
            "empty_state": {
                "title": "No resume analyses yet",
                "description": "Upload your resume and a target job description to generate your first placement readiness report.",
                "icon": "file-text",
                "primary_action": {"label": "Analyze Your Resume", "url": "/analyze"},
                "secondary_action": None,
            },
        }

    return {
        "success": True,
        "state": "ready",
        "items": list(records),
        "empty_state": None,
    }


def build_offline_history_fallback(cached_count: int = 0) -> Dict[str, Any]:
    """Provides a clear fallback descriptor when offline or timed out."""
    return {
        "state": "load_error",
        "title": "History unavailable while offline",
        "description": (
            f"You have {cached_count} cached report(s) available locally."
            if cached_count > 0
            else "Reconnect to the internet to load your saved analysis history."
        ),
        "can_retry": True,
    }
