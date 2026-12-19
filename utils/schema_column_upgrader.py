"""
Idempotent Optional Column Upgrader (utils/schema_column_upgrader.py)
=====================================================================
Safely inspects existing SQLite table columns via `PRAGMA table_info()`
and adds missing optional columns with safe defaults without failing if
the column already exists or if older databases lack newer columns (#1593).
"""

import re
import sqlite3
from typing import Any, Dict, List, Set, Tuple

_VALID_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

OPTIONAL_COLUMN_SPECS: Dict[str, List[Tuple[str, str]]] = {
    "analyses": [
        ("target_company", "TEXT DEFAULT ''"),
        ("confidence_level", "TEXT DEFAULT 'medium'"),
        ("is_archived", "INTEGER DEFAULT 0"),
    ],
    "job_applications": [
        ("recruiter_email", "TEXT DEFAULT ''"),
        ("follow_up_date", "TEXT DEFAULT ''"),
        ("priority_tag", "TEXT DEFAULT 'normal'"),
    ],
}


def get_existing_columns(conn: sqlite3.Connection, table_name: str) -> Set[str]:
    from utils.sql_safety import build_pragma_table_info_sql

    if not _VALID_IDENT.match(table_name):
        raise ValueError(f"Invalid table name: {table_name!r}")
    rows = conn.execute(build_pragma_table_info_sql(table_name)).fetchall()
    return {row[1] for row in rows}


def ensure_optional_columns(
    conn: sqlite3.Connection,
    table_name: str,
    columns: List[Tuple[str, str]],
) -> Dict[str, Any]:
    """
    Adds any missing optional columns to `table_name` idempotently.
    Returns a summary of added vs already-present columns.
    """
    existing = get_existing_columns(conn, table_name)
    if not existing:
        return {
            "success": False,
            "table": table_name,
            "error": f"Table '{table_name}' does not exist.",
            "added_columns": [],
            "skipped_columns": [],
        }

    added: List[str] = []
    skipped: List[str] = []

    for col_name, col_def in columns:
        if not _VALID_IDENT.match(col_name):
            raise ValueError(f"Invalid column name: {col_name!r}")
        if col_name in existing:
            skipped.append(col_name)
            continue
        from utils.sql_safety import build_alter_add_column_sql

        conn.execute(build_alter_add_column_sql(table_name, col_name, col_def))
        added.append(col_name)

    conn.commit()
    return {
        "success": True,
        "table": table_name,
        "added_columns": added,
        "skipped_columns": skipped,
    }


def upgrade_all_optional_columns(conn: sqlite3.Connection) -> Dict[str, Any]:
    results: Dict[str, Any] = {}
    for table, specs in OPTIONAL_COLUMN_SPECS.items():
        if get_existing_columns(conn, table):
            results[table] = ensure_optional_columns(conn, table, specs)
    return {"success": True, "tables": results}
