"""
Database Backup Verification Dashboard Subsystem (utils/backup_verification_dashboard.py)
========================================================================================
Provides complete backup inspection, integrity verification, table row metrics,
staleness/recency warning alerts, and on-demand integrity checks for administrators (Issue #792).
"""

import os
import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

from utils.backup_restoration import (
    get_backup_storage_directory,
    list_available_backups,
    validate_backup_file,
)

logger = logging.getLogger(__name__)

# Backup staleness threshold: warn if no backup within last 24 hours
STALENESS_THRESHOLD_HOURS = 24.0


def get_backup_verification_summary() -> Dict[str, Any]:
    """
    Scans the backup directory, runs integrity validation on each backup,
    calculates row counts, checks staleness, and compiles a comprehensive dashboard payload.
    """
    backup_dir = get_backup_storage_directory()
    available_files = list_available_backups()
    
    inspected_backups: List[Dict[str, Any]] = []
    total_size_bytes = 0
    valid_count = 0
    corrupt_count = 0
    now = time.time()

    for item in available_files:
        filepath = item["filepath"]
        val_result = validate_backup_file(filepath)
        total_size_bytes += item["size_bytes"]

        age_hours = round((now - item["modified_at"]) / 3600.0, 2)
        is_stale = age_hours > STALENESS_THRESHOLD_HOURS

        if val_result["valid"]:
            valid_count += 1
        else:
            corrupt_count += 1

        total_rows = sum(val_result.get("table_counts", {}).values())

        inspected_backups.append({
            "filename": item["filename"],
            "filepath": filepath,
            "size_kb": item["size_kb"],
            "modified_time_str": item["modified_time_str"],
            "age_hours": age_hours,
            "is_stale": is_stale,
            "valid": val_result["valid"],
            "errors": val_result.get("errors", []),
            "tables": val_result.get("tables", []),
            "table_counts": val_result.get("table_counts", {}),
            "total_rows": total_rows,
        })

    most_recent = inspected_backups[0] if inspected_backups else None
    latest_backup_age_hours = most_recent["age_hours"] if most_recent else None
    has_recent_valid_backup = (
        bool(most_recent and most_recent["valid"] and not most_recent["is_stale"])
    )

    # Health status logic
    if not inspected_backups:
        status_label = "CRITICAL"
        status_message = "No database backups found! Configure scheduled backups immediately."
    elif corrupt_count > 0:
        status_label = "WARNING"
        status_message = f"Found {corrupt_count} corrupt backup(s) that failed integrity checks."
    elif not has_recent_valid_backup:
        status_label = "WARNING"
        status_message = f"Latest backup is {latest_backup_age_hours} hours old (threshold is {STALENESS_THRESHOLD_HOURS}h)."
    else:
        status_label = "HEALTHY"
        status_message = f"All {valid_count} backups verified. Most recent backup is fresh and valid."

    return {
        "status": status_label,
        "message": status_message,
        "backup_storage_directory": backup_dir,
        "total_backups_count": len(inspected_backups),
        "valid_backups_count": valid_count,
        "corrupt_backups_count": corrupt_count,
        "total_storage_mb": round(total_size_bytes / (1024 * 1024), 2),
        "staleness_threshold_hours": STALENESS_THRESHOLD_HOURS,
        "latest_backup_age_hours": latest_backup_age_hours,
        "has_recent_valid_backup": has_recent_valid_backup,
        "backups": inspected_backups,
    }


def verify_specific_backup(filename: str) -> Dict[str, Any]:
    """
    Runs an on-demand, deep integrity check for a specific named backup file.
    """
    backup_dir = get_backup_storage_directory()
    safe_name = os.path.basename(filename)
    target_path = os.path.join(backup_dir, safe_name)

    if not os.path.exists(target_path):
        return {
            "success": False,
            "filename": safe_name,
            "error": "Backup file not found",
        }

    validation = validate_backup_file(target_path)
    stat = os.stat(target_path)
    age_hours = round((time.time() - stat.st_mtime) / 3600.0, 2)

    return {
        "success": True,
        "filename": safe_name,
        "size_kb": round(stat.st_size / 1024, 2),
        "modified_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)),
        "age_hours": age_hours,
        "is_stale": age_hours > STALENESS_THRESHOLD_HOURS,
        "valid": validation["valid"],
        "tables": validation.get("tables", []),
        "table_counts": validation.get("table_counts", {}),
        "total_rows": sum(validation.get("table_counts", {}).values()),
        "errors": validation.get("errors", []),
    }
