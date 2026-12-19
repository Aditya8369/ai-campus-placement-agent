"""Standard JSON API content-type and required-field validation helpers."""

from __future__ import annotations

from typing import Any, Dict, Iterable, Tuple


def validate_json_content_type(content_type: str | None) -> bool:
    """Return True when the Content-Type header indicates application/json."""
    if not content_type:
        return False
    return content_type.split(";", 1)[0].strip().lower() == "application/json"


def validate_required_fields(payload: Any, required: Iterable[str]) -> Tuple[bool, list]:
    """Check that payload is a dict containing all non-empty required keys."""
    if not isinstance(payload, dict):
        return False, ["Request body must be a JSON object."]
    missing = [field for field in required if field not in payload or payload[field] is None]
    return len(missing) == 0, missing
