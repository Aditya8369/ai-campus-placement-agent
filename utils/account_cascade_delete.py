"""
Cascade Account Deletion Service (utils/account_cascade_delete.py)
==================================================================
Deletes a student account along with all related interview sessions,
job applications, saved analyses, and notes inside a single atomic
SQLite transaction so no orphaned personal records remain (#1584).
"""

import sqlite3
from typing import Any, Dict, List

RELATED_TABLES: List[tuple] = [
    ("interviews", "student_id"),
    ("job_applications", "student_id"),
    ("analyses", "student_id"),
    ("preparation_notes", "student_id"),
]


def delete_account_and_related_data(
    conn: sqlite3.Connection,
    student_id: str,
) -> Dict[str, Any]:
    """
    Atomically deletes `student_id` from `users` and all related tables.
    Rolls back all deletions if any step fails.
    """
    if not student_id or not student_id.strip():
        return {"success": False, "error": "student_id is required."}

    deleted_counts: Dict[str, int] = {}
    existing_tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }

    try:
        conn.execute("BEGIN")
        for table_name, col_name in RELATED_TABLES:
            if table_name in existing_tables:
                cur = conn.execute(f"DELETE FROM {table_name} WHERE {col_name} = ?", (student_id,))
                deleted_counts[table_name] = cur.rowcount

        if "users" in existing_tables:
            cur = conn.execute("DELETE FROM users WHERE id = ?", (student_id,))
            deleted_counts["users"] = cur.rowcount

        conn.commit()
        return {
            "success": True,
            "student_id": student_id,
            "deleted_counts": deleted_counts,
            "total_removed": sum(deleted_counts.values()),
        }
    except Exception as exc:
        conn.rollback()
        return {
            "success": False,
            "rolled_back": True,
            "error": str(exc),
        }
