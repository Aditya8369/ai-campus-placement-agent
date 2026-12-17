"""Safe stage-update helper that preserves unrelated application fields.

Ensures moving an application to a new stage updates only `stage` (and
optionally `updated_at`) without discarding notes, dates, links, or other
metadata unless explicitly requested.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional


def update_application_stage_preserving_fields(
    application: Dict[str, Any],
    new_stage: str,
    explicit_clear_fields: Optional[Iterable[str]] = None,
    updated_at: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a new application dict with updated stage while preserving other fields."""
    if not isinstance(application, dict):
        raise TypeError("application must be a dictionary.")
    cleaned_stage = (new_stage or "").strip()
    if not cleaned_stage:
        raise ValueError("new_stage must be a non-empty string.")

    updated = copy.deepcopy(application)
    updated["stage"] = cleaned_stage
    updated["updated_at"] = updated_at or datetime.now(timezone.utc).isoformat()

    for field_name in explicit_clear_fields or []:
        if field_name in updated and field_name not in ("id", "stage", "updated_at"):
            updated[field_name] = ""

    return updated
