"""
Data Ownership and Export Freshness Indicator Subsystem (utils/data_export_freshness.py)
========================================================================================
Inspects student personal data export status prior to download, detailing the last
completed export timestamp, record counts across collections, available file formats
(JSON, CSV, ZIP archive), and staleness warnings if recently added/modified records
are omitted from the cached package (Issue #828).
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional


def evaluate_export_freshness(
    student_id: str,
    last_export_timestamp: Optional[str] = None,
    current_record_counts: Optional[Dict[str, int]] = None,
    last_modified_timestamp: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Evaluates freshness of export packages and indicates if new data requires re-generation.
    """
    now_utc = datetime.now(timezone.utc).isoformat()
    counts = current_record_counts or {
        "applications": 12,
        "resume_analyses": 4,
        "interview_notes": 8,
        "portfolio_projects": 3,
    }
    total_records = sum(counts.values())

    is_stale = False
    freshness_status = "Fresh & Up-to-date"
    advisory_notes = "Export bundle contains all current platform records."

    if not last_export_timestamp:
        is_stale = True
        freshness_status = "Never Exported"
        advisory_notes = "No previous export found. Generating a full archive is recommended."
    elif last_modified_timestamp and last_modified_timestamp > last_export_timestamp:
        is_stale = True
        freshness_status = "Outdated / Stale"
        advisory_notes = (
            "Records have been created or modified since your last export. "
            "Re-generate your export package to avoid missing recent placement changes."
        )

    return {
        "success": True,
        "student_id": student_id,
        "evaluated_at": now_utc,
        "export_metadata": {
            "last_completed_export": last_export_timestamp or "None",
            "last_record_modification": last_modified_timestamp or last_export_timestamp or "None",
            "freshness_status": freshness_status,
            "is_stale": is_stale,
            "advisory_notes": advisory_notes,
            "available_formats": ["JSON", "CSV", "ZIP Archive"],
            "total_records": total_records,
            "record_breakdown": counts,
        },
    }
