"""Guard helper to detect sensitive keys in API response payloads."""

from __future__ import annotations

from typing import Any, List, Set

SENSITIVE_KEYS: Set[str] = {"password", "password_hash", "secret", "api_key", "token", "private_key"}


def find_sensitive_keys(payload: Any, *, prefix: str = "") -> List[str]:
    """Recursively return dotted paths of any sensitive keys found in payload."""
    found: List[str] = []
    if isinstance(payload, dict):
        for k, v in payload.items():
            path = f"{prefix}.{k}" if prefix else str(k)
            if str(k).lower() in SENSITIVE_KEYS:
                found.append(path)
            found.extend(find_sensitive_keys(v, prefix=path))
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            found.extend(find_sensitive_keys(item, prefix=f"{prefix}[{idx}]"))
    return found
