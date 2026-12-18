"""Campus-drive round progress tracker."""

from __future__ import annotations

from typing import Dict, List


def summarize_drive_rounds(rounds: List[Dict[str, str]]) -> Dict[str, object]:
    """Summarize total, passed, pending, and failed campus-drive rounds."""
    counts = {"passed": 0, "failed": 0, "pending": 0}
    for r in rounds:
        status = str(r.get("status", "pending")).strip().lower()
        if status not in counts:
            status = "pending"
        counts[status] += 1
    return {"total": len(rounds), **counts}
