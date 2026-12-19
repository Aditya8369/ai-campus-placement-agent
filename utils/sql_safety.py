"""
Centralized SQL Identifier Allowlists & Safe Query Assembly (#2069)
==================================================================
Provides strict identifier validation, allowlisted sort/order resolution,
placeholder generation, and static SQL assembly helpers without f-strings
or ``str.format()``.
"""

from __future__ import annotations

import re
from typing import Any, Collection, Iterable, List, Mapping, Optional, Sequence, Tuple

_SQL_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def require_valid_identifier(identifier: str, kind: str = "identifier") -> str:
    """Validate that ``identifier`` is a bare alphanumeric/underscore SQL name."""
    cleaned = str(identifier or "").strip()
    if not _SQL_IDENTIFIER_RE.match(cleaned):
        raise ValueError(f"Invalid SQL {kind}: {identifier!r}")
    return cleaned


def require_allowlisted(
    value: str,
    allowlist: Collection[str],
    kind: str = "identifier",
) -> str:
    """Verify ``value`` is a valid SQL identifier present in ``allowlist``."""
    cleaned = require_valid_identifier(value, kind=kind)
    if cleaned not in allowlist:
        raise ValueError(f"Disallowed SQL {kind}: {cleaned!r}")
    return cleaned


def validate_identifiers(
    values: Iterable[str],
    allowlist: Optional[Collection[str]] = None,
    kind: str = "column",
) -> List[str]:
    """Validate a sequence of SQL identifiers, enforcing ``allowlist`` when supplied."""
    out: List[str] = []
    for item in values:
        if allowlist is not None:
            out.append(require_allowlisted(item, allowlist, kind=kind))
        else:
            out.append(require_valid_identifier(item, kind=kind))
    return out


def placeholder_list(count: int) -> str:
    """Return a SQLite ``?`` placeholder string of length ``count``."""
    n = int(count)
    if n < 1:
        raise ValueError("Placeholder count must be at least 1.")
    return ", ".join(["?"] * n)


def resolve_sort_clause(
    sort_by: Optional[str],
    sort_map: Mapping[str, str],
    default_key: str,
) -> str:
    """
    Resolve a user-supplied ``sort_by`` key to a static ORDER BY expression
    from ``sort_map``, falling back safely to ``sort_map[default_key]``.
    """
    key = (sort_by or "").strip()
    if key in sort_map:
        return sort_map[key]
    return sort_map[default_key]


def build_where_sql(conditions: Sequence[str], leading_where: bool = True) -> str:
    """Join parameterized SQL predicate snippets with AND."""
    clean = [c.strip() for c in conditions if c and c.strip()]
    if not clean:
        return ""
    joined = " AND ".join(clean)
    return ("WHERE " + joined) if leading_where else joined


def build_assignments_sql(
    columns: Iterable[str],
    allowlist: Optional[Collection[str]] = None,
) -> str:
    """Build ``col1 = ?, col2 = ?`` after validating every column name."""
    valid_cols = validate_identifiers(columns, allowlist=allowlist, kind="column")
    if not valid_cols:
        raise ValueError("At least one column is required for UPDATE assignments.")
    return ", ".join([col + " = ?" for col in valid_cols])


def build_pragma_table_info_sql(
    table_name: str,
    allowlist: Optional[Collection[str]] = None,
) -> str:
    """Build a safe ``PRAGMA table_info(...)`` statement."""
    valid_table = (
        require_allowlisted(table_name, allowlist, kind="table")
        if allowlist is not None
        else require_valid_identifier(table_name, kind="table")
    )
    return "PRAGMA table_info(" + valid_table + ")"


def build_alter_add_column_sql(
    table_name: str,
    column_name: str,
    column_def: str,
    table_allowlist: Optional[Collection[str]] = None,
    column_allowlist: Optional[Collection[str]] = None,
) -> str:
    """Build a safe ``ALTER TABLE <table> ADD COLUMN <col> <def>`` statement."""
    valid_table = (
        require_allowlisted(table_name, table_allowlist, kind="table")
        if table_allowlist is not None
        else require_valid_identifier(table_name, kind="table")
    )
    valid_col = (
        require_allowlisted(column_name, column_allowlist, kind="column")
        if column_allowlist is not None
        else require_valid_identifier(column_name, kind="column")
    )
    clean_def = str(column_def or "").strip()
    if not clean_def or ";" in clean_def:
        raise ValueError(f"Invalid SQL column definition: {column_def!r}")
    return "ALTER TABLE " + valid_table + " ADD COLUMN " + valid_col + " " + clean_def


def build_select_sql(
    table_name: str,
    columns: Sequence[str] = ("*",),
    where_sql: str = "",
    order_by_sql: str = "",
    limit_sql: str = "",
    table_allowlist: Optional[Collection[str]] = None,
) -> str:
    """Assemble a SELECT statement from validated table/columns and static clauses."""
    valid_table = (
        require_allowlisted(table_name, table_allowlist, kind="table")
        if table_allowlist is not None
        else require_valid_identifier(table_name, kind="table")
    )
    if list(columns) == ["*"]:
        cols_part = "*"
    elif list(columns) == ["COUNT(*)"]:
        cols_part = "COUNT(*)"
    else:
        valid_cols = [require_valid_identifier(c, kind="column") for c in columns]
        cols_part = ", ".join(valid_cols)

    parts: List[str] = ["SELECT", cols_part, "FROM", valid_table]
    if where_sql:
        parts.append(where_sql.strip())
    if order_by_sql:
        parts.append(order_by_sql.strip())
    if limit_sql:
        parts.append(limit_sql.strip())
    return " ".join(parts)


def build_update_sql(
    table_name: str,
    assignments_sql: str,
    where_sql: str,
    table_allowlist: Optional[Collection[str]] = None,
) -> str:
    """Assemble an UPDATE statement from validated table, assignments, and WHERE clause."""
    valid_table = (
        require_allowlisted(table_name, table_allowlist, kind="table")
        if table_allowlist is not None
        else require_valid_identifier(table_name, kind="table")
    )
    parts = ["UPDATE", valid_table, "SET", assignments_sql.strip()]
    if where_sql:
        parts.append(where_sql.strip())
    return " ".join(parts)


def build_delete_sql(
    table_name: str,
    where_sql: str,
    table_allowlist: Optional[Collection[str]] = None,
) -> str:
    """Assemble a DELETE statement from a validated table name and WHERE clause."""
    valid_table = (
        require_allowlisted(table_name, table_allowlist, kind="table")
        if table_allowlist is not None
        else require_valid_identifier(table_name, kind="table")
    )
    parts = ["DELETE FROM", valid_table]
    if where_sql:
        parts.append(where_sql.strip())
    return " ".join(parts)


__all__ = [
    "build_alter_add_column_sql",
    "build_assignments_sql",
    "build_delete_sql",
    "build_pragma_table_info_sql",
    "build_select_sql",
    "build_update_sql",
    "build_where_sql",
    "placeholder_list",
    "require_allowlisted",
    "require_valid_identifier",
    "resolve_sort_clause",
    "validate_identifiers",
]
