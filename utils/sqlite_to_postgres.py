"""Prototype helper for SQLite-to-PostgreSQL schema type mapping."""

from __future__ import annotations

from typing import Dict

TYPE_MAP: Dict[str, str] = {
    "INTEGER": "BIGINT",
    "REAL": "DOUBLE PRECISION",
    "TEXT": "TEXT",
    "BLOB": "BYTEA",
    "BOOLEAN": "BOOLEAN",
}


def map_sqlite_type(sqlite_type: str) -> str:
    """Map a SQLite column type string to a PostgreSQL column type."""
    normalized = (sqlite_type or "").strip().upper().split("(", 1)[0]
    return TYPE_MAP.get(normalized, "TEXT")
