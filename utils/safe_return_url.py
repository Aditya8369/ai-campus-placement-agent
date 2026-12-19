"""Safe Redirect & Return-URL Validation (#2068).

Ensures user-supplied redirect targets (such as ``next`` query/form parameters
and ``Referer`` values) are accepted only when they are relative paths on the
same host. Absolute URLs, protocol-relative URLs, control-character payloads,
and backslash tricks are rejected and replaced by the home page (``"/"``).
"""

from __future__ import annotations

from typing import Optional
from urllib.parse import unquote, urlparse

HOME_FALLBACK_URL = "/"
DEFAULT_FALLBACK_URL = "/dashboard"


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def is_safe_local_return_url(target_url: Optional[str]) -> bool:
    """Return True only if ``target_url`` is a safe relative path on this host."""
    if not target_url or not isinstance(target_url, str):
        return False
    if _has_control_chars(target_url):
        return False

    cleaned = target_url.strip()
    if not cleaned:
        return False

    # Must be a single-slash root-relative path; reject literal backslashes anywhere.
    if not cleaned.startswith("/") or cleaned.startswith("//") or "\\" in cleaned:
        return False

    # Guard the path segment against single/double URL-encoded backslashes or slashes.
    path_part = cleaned.split("?", 1)[0].split("#", 1)[0]
    unquoted_once = unquote(path_part)
    unquoted_twice = unquote(unquoted_once)
    for variant in (unquoted_once, unquoted_twice):
        if _has_control_chars(variant) or "\\" in variant or variant.startswith("//"):
            return False

    parsed = urlparse(cleaned)
    if parsed.scheme or parsed.netloc:
        return False

    # Extra defense against parser/browser normalization differences on the path.
    parsed_normalized = urlparse(cleaned.replace("\\", "/"))
    if parsed_normalized.scheme or parsed_normalized.netloc:
        return False

    return True


def get_safe_redirect_target(
    target_url: Optional[str],
    fallback_url: str = HOME_FALLBACK_URL,
) -> str:
    """Return a validated relative redirect path, or ``fallback_url`` (``"/"``) if unsafe."""
    if is_safe_local_return_url(target_url):
        return target_url.strip()  # type: ignore[union-attr]
    return fallback_url


def resolve_user_redirect(
    *user_targets: Optional[str],
    default_url: str = HOME_FALLBACK_URL,
    unsafe_fallback_url: str = HOME_FALLBACK_URL,
) -> str:
    """Resolve user-supplied redirect candidates in priority order.

    If a non-empty user-supplied value is present:
    - Return it (trimmed) when ``is_safe_local_return_url`` is True.
    - Otherwise reject it immediately and return ``unsafe_fallback_url`` (``"/"``),
      never falling through to lower-priority candidates.

    Only when all user-supplied candidates are missing or blank is ``default_url``
    returned.
    """
    for candidate in user_targets:
        if candidate is None or not isinstance(candidate, str) or not candidate.strip():
            continue
        return get_safe_redirect_target(candidate, fallback_url=unsafe_fallback_url)
    return default_url


def resolve_post_renewal_redirect(
    intended_url: Optional[str],
    fallback_url: str = DEFAULT_FALLBACK_URL,
) -> str:
    """Return intended_url if it is a safe local path, otherwise fallback_url."""
    return get_safe_redirect_target(intended_url, fallback_url=fallback_url)


__all__ = [
    "DEFAULT_FALLBACK_URL",
    "HOME_FALLBACK_URL",
    "get_safe_redirect_target",
    "is_safe_local_return_url",
    "resolve_post_renewal_redirect",
    "resolve_user_redirect",
]
