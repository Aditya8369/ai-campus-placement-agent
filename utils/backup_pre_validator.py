"""
Pre-Import Backup Schema & Integrity Validator (utils/backup_pre_validator.py)
==============================================================================
Validates the entire imported backup JSON structure, schema version, checksum,
and per-collection record schemas *before* any database writes are performed,
preventing partial or corrupted state (#1596).
"""

import hashlib
import json
from typing import Any, Dict, List, Optional

SUPPORTED_SCHEMA_VERSIONS = {"1.0", "1.1", "2.0"}
ALLOWED_COLLECTIONS = {"applications", "analyses", "interviews", "notes", "profile"}


def compute_payload_checksum(collections: Dict[str, Any]) -> str:
    canonical = json.dumps(collections, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_backup_before_apply(
    backup_doc: Any,
    require_checksum: bool = False,
) -> Dict[str, Any]:
    """
    Performs dry-run validation of `backup_doc` prior to applying any changes.
    Returns `can_apply=True` only when zero blocking errors are found.
    """
    errors: List[Dict[str, Any]] = []
    warnings: List[str] = []

    if not isinstance(backup_doc, dict):
        return {
            "can_apply": False,
            "errors": [{"field": "root", "message": "Backup file must be a JSON object."}],
            "warnings": [],
            "record_counts": {},
        }

    version = str(backup_doc.get("schema_version", "")).strip()
    if not version:
        errors.append({"field": "schema_version", "message": "Missing required 'schema_version'."})
    elif version not in SUPPORTED_SCHEMA_VERSIONS:
        errors.append({
            "field": "schema_version",
            "message": f"Unsupported schema_version '{version}'. Supported: {sorted(SUPPORTED_SCHEMA_VERSIONS)}.",
        })

    collections = backup_doc.get("collections")
    if not isinstance(collections, dict) or not collections:
        errors.append({"field": "collections", "message": "'collections' must be a non-empty object."})
        collections = {}

    # Optional or required checksum verification
    declared_checksum: Optional[str] = backup_doc.get("checksum_sha256")
    if declared_checksum:
        actual = compute_payload_checksum(collections)
        if actual != declared_checksum:
            errors.append({
                "field": "checksum_sha256",
                "message": "Backup checksum mismatch: file may be corrupted or modified.",
            })
    elif require_checksum:
        errors.append({"field": "checksum_sha256", "message": "Missing required SHA-256 checksum."})
    else:
        warnings.append("No checksum_sha256 provided; integrity verification skipped.")

    record_counts: Dict[str, int] = {}
    for col_name, items in collections.items():
        if col_name not in ALLOWED_COLLECTIONS:
            errors.append({
                "field": f"collections.{col_name}",
                "message": f"Unknown backup collection '{col_name}'.",
            })
            continue

        if col_name == "profile":
            if not isinstance(items, dict):
                errors.append({"field": "collections.profile", "message": "Profile must be an object."})
            else:
                record_counts["profile"] = 1
            continue

        if not isinstance(items, list):
            errors.append({
                "field": f"collections.{col_name}",
                "message": f"Collection '{col_name}' must be a list of records.",
            })
            continue

        seen_ids = set()
        for idx, rec in enumerate(items):
            if not isinstance(rec, dict) or not rec.get("id"):
                errors.append({
                    "field": f"collections.{col_name}[{idx}]",
                    "message": "Each record must be an object with a non-empty 'id'.",
                })
                continue
            rid = str(rec["id"])
            if rid in seen_ids:
                errors.append({
                    "field": f"collections.{col_name}[{idx}].id",
                    "message": f"Duplicate record id '{rid}' within '{col_name}'.",
                })
            seen_ids.add(rid)
        record_counts[col_name] = len(items)

    return {
        "can_apply": len(errors) == 0,
        "schema_version": version,
        "errors": errors,
        "warnings": warnings,
        "record_counts": record_counts,
    }
