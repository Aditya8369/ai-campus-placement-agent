"""Optional preferred display-name resolution for report headings.

Allows students to use a preferred name in exported report headings without
modifying or overwriting the extracted name in the source resume data.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, Optional


def resolve_report_heading_name(
    extracted_name: Optional[str],
    preferred_name: Optional[str] = None,
) -> str:
    """Return preferred_name if provided, otherwise fall back to extracted_name."""
    pref = " ".join((preferred_name or "").split())
    if pref:
        return pref[:120]
    ext = " ".join((extracted_name or "").split())
    return ext or "Candidate"


def apply_preferred_name_to_report(
    report_payload: Dict[str, Any],
    preferred_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Attach `report_heading_name` to a report copy without mutating resume data."""
    updated = copy.deepcopy(report_payload or {})
    extracted = updated.get("candidate_name") or updated.get("extracted_name")
    updated["report_heading_name"] = resolve_report_heading_name(extracted, preferred_name)
    return updated
