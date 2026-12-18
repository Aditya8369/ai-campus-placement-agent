"""Public vs. protected health check response filtering.

Ensures unauthenticated public health endpoints expose only minimal
operational availability status, while stripping filesystem paths,
dependency versions, environment secrets, and internal diagnostics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional


PUBLIC_ALLOWED_KEYS = frozenset({"status", "healthy", "timestamp"})

SENSITIVE_DIAGNOSTIC_KEYS = frozenset(
    {
        "db_path",
        "database_url",
        "sqlite_path",
        "filesystem_path",
        "python_version",
        "dependencies",
        "env",
        "secrets",
        "api_key",
        "config",
        "host",
        "port",
        "traceback",
    }
)


@dataclass(frozen=True)
class HealthCheckResponse:
    """Structured health response separated into public and diagnostic views."""

    status: str  # "ok", "degraded", "unavailable"
    healthy: bool
    timestamp: str
    diagnostics: Dict[str, Any] = field(default_factory=dict)

    def to_public_dict(self) -> Dict[str, Any]:
        """Return minimal non-sensitive status for unauthenticated public checks."""
        return {
            "status": self.status,
            "healthy": self.healthy,
            "timestamp": self.timestamp,
        }

    def to_protected_dict(self) -> Dict[str, Any]:
        """Return full diagnostics (with secrets redacted) for authorized admins."""
        return {
            "status": self.status,
            "healthy": self.healthy,
            "timestamp": self.timestamp,
            "diagnostics": redact_sensitive_diagnostics(self.diagnostics),
        }


def redact_sensitive_diagnostics(diagnostics: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Redact secret-bearing keys from protected diagnostic payloads."""
    if not isinstance(diagnostics, dict):
        return {}
    cleaned: Dict[str, Any] = {}
    for key, value in diagnostics.items():
        lowered = str(key).lower()
        if any(tok in lowered for tok in ("secret", "key", "token", "password", "database_url")):
            cleaned[key] = "[REDACTED]"
        elif isinstance(value, dict):
            cleaned[key] = redact_sensitive_diagnostics(value)
        else:
            cleaned[key] = value
    return cleaned


def build_health_response(
    is_healthy: bool,
    timestamp: str,
    is_authenticated_admin: bool = False,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build either a minimal public health payload or a protected admin payload."""
    status = "ok" if is_healthy else "degraded"
    hc = HealthCheckResponse(
        status=status,
        healthy=bool(is_healthy),
        timestamp=timestamp,
        diagnostics=diagnostics or {},
    )
    if is_authenticated_admin:
        return hc.to_protected_dict()
    return hc.to_public_dict()


def contains_sensitive_health_fields(payload: Dict[str, Any]) -> List[str]:
    """Return any sensitive or internal diagnostic keys found in a public payload."""
    found: List[str] = []
    for key in (payload or {}):
        if str(key).lower() in SENSITIVE_DIAGNOSTIC_KEYS or str(key) not in PUBLIC_ALLOWED_KEYS:
            found.append(str(key))
    return found
