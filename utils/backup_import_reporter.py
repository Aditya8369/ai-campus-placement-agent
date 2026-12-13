"""
Partial Backup-Import Failure Reporter (utils/backup_import_reporter.py)
========================================================================
Processes personal data backup imports record-by-record, allowing valid
records to be imported while collecting structured record-level failure
details (collection, record index/id, reason, and remediation hint) (#1597).
"""

from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional


REQUIRED_FIELDS_BY_COLLECTION: Dict[str, List[str]] = {
    "applications": ["id", "company", "role"],
    "analyses": ["id", "ats_score"],
    "interviews": ["id", "question"],
    "notes": ["id", "content"],
}


def validate_backup_record(collection: str, record: Any) -> Optional[str]:
    """Returns an error string if `record` is invalid for `collection`, else None."""
    if not isinstance(record, dict):
        return f"Expected object/dict in '{collection}', got {type(record).__name__}."

    required = REQUIRED_FIELDS_BY_COLLECTION.get(collection, ["id"])
    missing = [f for f in required if record.get(f) in (None, "")]
    if missing:
        return f"Missing required field(s): {', '.join(missing)}."

    if collection == "analyses":
        try:
            score = float(record["ats_score"])
            if score < 0 or score > 100:
                return f"ats_score ({score}) must be between 0 and 100."
        except (TypeError, ValueError):
            return f"ats_score must be numeric, got {record.get('ats_score')!r}."

    return None


def import_backup_with_partial_report(
    backup_payload: Dict[str, List[Dict[str, Any]]],
    persist_fn: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Imports all valid records from `backup_payload` and returns a detailed
    summary of succeeded vs failed records with per-record diagnostics.
    """
    if not isinstance(backup_payload, dict):
        return {
            "success": False,
            "status": "failed",
            "error": "Backup payload must be a JSON object keyed by collection name.",
            "imported_count": 0,
            "failed_count": 0,
            "failures": [],
        }

    imported_counts: Dict[str, int] = {}
    failures: List[Dict[str, Any]] = []
    total_attempted = 0
    total_imported = 0

    for collection, records in backup_payload.items():
        if not isinstance(records, list):
            failures.append({
                "collection": collection,
                "record_index": None,
                "record_id": None,
                "reason": f"Collection '{collection}' must be a list of records.",
                "remediation": "Ensure the exported JSON array for this section is intact.",
            })
            continue

        imported_counts.setdefault(collection, 0)
        for idx, rec in enumerate(records):
            total_attempted += 1
            rec_id = rec.get("id") if isinstance(rec, dict) else None
            err = validate_backup_record(collection, rec)
            if err:
                failures.append({
                    "collection": collection,
                    "record_index": idx,
                    "record_id": rec_id,
                    "reason": err,
                    "remediation": "Fix or remove this record in the backup file and re-import.",
                })
                continue

            if persist_fn is not None:
                try:
                    persist_fn(collection, rec)
                except Exception as exc:
                    failures.append({
                        "collection": collection,
                        "record_index": idx,
                        "record_id": rec_id,
                        "reason": f"Storage error: {exc}",
                        "remediation": "Retry importing this record or check for duplicate IDs.",
                    })
                    continue

            imported_counts[collection] += 1
            total_imported += 1

    if total_imported == 0 and failures:
        status = "failed"
    elif failures:
        status = "partial_success"
    else:
        status = "completed"

    return {
        "success": status in ("completed", "partial_success"),
        "status": status,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "total_attempted": total_attempted,
        "imported_count": total_imported,
        "failed_count": len(failures),
        "imported_by_collection": imported_counts,
        "failures": failures,
    }
