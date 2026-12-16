"""Demo-mode sample content marking and persistence guard.

Ensures that sample resumes and demo analyses remain clearly labeled across
results, exports, and downstream views, and prevents demo records from being
persisted as real student history.
"""

from __future__ import annotations

from typing import Any, Dict


SAMPLE_BADGE_TEXT = "SAMPLE DEMO DATA — Not a real student analysis"


def mark_payload_as_sample(payload: Dict[str, Any], demo_scenario: str = "default") -> Dict[str, Any]:
    """Attach explicit sample/demo provenance metadata to a result or export payload."""
    marked = dict(payload or {})
    marked["is_sample_demo"] = True
    marked["can_persist_to_history"] = False
    marked["sample_badge"] = SAMPLE_BADGE_TEXT
    marked["demo_scenario"] = demo_scenario
    return marked


def is_sample_payload(payload: Optional[Dict[str, Any]]) -> bool:
    """Return True if a payload is derived from the sample demo flow."""
    if not isinstance(payload, dict):
        return False
    return bool(payload.get("is_sample_demo"))


def should_save_to_user_history(payload: Dict[str, Any]) -> bool:
    """Prevent sample-derived payloads from being saved as real user history."""
    return not is_sample_payload(payload)
