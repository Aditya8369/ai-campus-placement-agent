"""Immutable export binding to prevent mixing two different analyses.

Binds each export operation to a deep-copied snapshot of a single analysis
record identified by `analysis_id`, so concurrent navigation or edits cannot
mix scores from one analysis with details from another.
"""

from __future__ import annotations

import copy
from typing import Any, Dict


def bind_export_to_analysis_record(
    analysis_id: str,
    record: Dict[str, Any],
) -> Dict[str, Any]:
    """Return an immutable-copy export payload bound to one analysis_id."""
    if not analysis_id or not str(analysis_id).strip():
        raise ValueError("analysis_id must be a non-empty string.")
    if not isinstance(record, dict):
        raise TypeError("record must be a dictionary.")

    record_id = str(record.get("id") or record.get("analysis_id") or "").strip()
    if record_id and record_id != str(analysis_id).strip():
        raise ValueError(
            f"Export record mismatch: expected '{analysis_id}', got '{record_id}'."
        )

    snapshot = copy.deepcopy(record)
    snapshot["export_analysis_id"] = str(analysis_id).strip()
    return snapshot
