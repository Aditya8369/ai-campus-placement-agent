"""Safe return-URL validation and restoration after session renewal.

Preserves a user's intended local destination when their session expires and
restores it after re-authentication, while rejecting open-redirect / external
URLs and falling back cleanly to the dashboard.
"""

from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse


DEFAULT_FALLBACK_URL = "/dashboard"


def is_safe_local_return_url(target_url: Optional[str]) -> bool:
    """Return True only if target_url is a safe relative local path."""
    if not target_url or not isinstance(target_url, str):
        return False
    cleaned = target_url.strip()
    if not cleaned.startswith("/") or cleaned.startswith("//") or "\\" in cleaned:
        return False
    parsed = urlparse(cleaned)
    return not parsed.scheme and not parsed.netloc


def resolve_post_renewal_redirect(
    intended_url: Optional[str],
    fallback_url: str = DEFAULT_FALLBACK_URL,
) -> str:
    """Return intended_url if it is a safe local path, otherwise fallback_url."""
    if is_safe_local_return_url(intended_url):
        return intended_url.strip()  # type: ignore[union-attr]
    return fallback_url
