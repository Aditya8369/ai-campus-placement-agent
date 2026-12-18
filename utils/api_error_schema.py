"""Standardized API error response builder.

Ensures all API routes return a consistent JSON error envelope with a stable
machine-readable `code`, safe human-readable `message`, `http_status`, and
optional `details` without leaking raw exception tracebacks.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple


def build_api_error(
    code: str,
    message: str,
    http_status: int = 400,
    details: Optional[Dict[str, Any]] = None,
    request_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], int]:
    """Build a standardized (payload, http_status) tuple for API error responses."""
    error_obj: Dict[str, Any] = {
        "code": str(code).strip() or "unknown_error",
        "message": str(message).strip() or "An error occurred.",
        "status": int(http_status),
    }
    if details:
        error_obj["details"] = dict(details)
    if request_id:
        error_obj["request_id"] = str(request_id)

    return {"ok": False, "error": error_obj}, int(http_status)


def validation_error(message: str, field: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """Return a standardized 400 validation error."""
    details = {"field": field} if field else None
    return build_api_error("validation_error", message, http_status=400, details=details)


def not_found_error(resource: str = "Resource") -> Tuple[Dict[str, Any], int]:
    """Return a standardized 404 not-found error."""
    return build_api_error("not_found", f"{resource} not found.", http_status=404)


def unauthorized_error(message: str = "Authentication required.") -> Tuple[Dict[str, Any], int]:
    """Return a standardized 401 unauthorized error."""
    return build_api_error("unauthorized", message, http_status=401)


def internal_server_error(request_id: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
    """Return a standardized 500 error without exposing raw exception text."""
    return build_api_error(
        "internal_error",
        "An unexpected server error occurred. Please try again later.",
        http_status=500,
        request_id=request_id,
    )
