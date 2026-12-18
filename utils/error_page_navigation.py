"""User-friendly error page context and safe navigation links.

Provides clear, non-technical error explanations and working navigation links
to a relevant parent page or dashboard without exposing stack traces or internal
file paths.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class ErrorPageViewModel:
    """View model for 404/500/403 error pages with safe navigation actions."""

    status_code: int
    title: str
    message: str
    primary_action_label: str
    primary_action_url: str
    secondary_links: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize view model for template rendering."""
        return {
            "status_code": self.status_code,
            "title": self.title,
            "message": self.message,
            "primary_action_label": self.primary_action_label,
            "primary_action_url": self.primary_action_url,
            "secondary_links": list(self.secondary_links),
        }


def build_error_page_view_model(
    status_code: int,
    is_authenticated: bool = True,
) -> ErrorPageViewModel:
    """Return safe, user-friendly error copy and working navigation links."""
    home_url = "/dashboard" if is_authenticated else "/"
    home_label = "Return to Dashboard" if is_authenticated else "Go to Home"

    if status_code == 404:
        return ErrorPageViewModel(
            status_code=404,
            title="Page Not Found",
            message="The page you requested could not be found or may have moved.",
            primary_action_label=home_label,
            primary_action_url=home_url,
            secondary_links=[
                {"label": "Resume Analyzer", "url": "/"},
                {"label": "Applications", "url": "/applications"},
            ],
        )

    if status_code == 403:
        return ErrorPageViewModel(
            status_code=403,
            title="Access Restricted",
            message="You do not have permission to view this page.",
            primary_action_label=home_label,
            primary_action_url=home_url,
            secondary_links=[{"label": "Sign In", "url": "/login"}],
        )

    return ErrorPageViewModel(
        status_code=int(status_code or 500),
        title="Something Went Wrong",
        message="We encountered a temporary issue loading this page. Please try again shortly.",
        primary_action_label=home_label,
        primary_action_url=home_url,
        secondary_links=[
            {"label": "Status Page", "url": "/status"},
        ],
    )
