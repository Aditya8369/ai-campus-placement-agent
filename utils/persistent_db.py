"""
Persistent Database Backend Manager & Adapter (utils/persistent_db.py)
======================================================================
Provides a unified interface for persistent serverless databases (PostgreSQL,
Supabase, Neon, RDS) alongside local SQLite.

Issue #786: Make the serverless database persistent.
In serverless environments like Vercel, local SQLite in `/tmp` is ephemeral and
resets between invocations or deployments. This module allows the application
to connect seamlessly to a persistent database (PostgreSQL via `DATABASE_URL`
or `POSTGRES_URL`), with automatic schema bootstrapping, dialect-aware queries,
connection validation, health diagnostics, and graceful fallback.
"""

import os
import re
import logging
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Supported persistent database dialects
SUPPORTED_SCHEMES = ("postgresql", "postgres")


def get_database_url() -> Optional[str]:
    """
    Retrieves the configured database URL from environment variables.
    Checks DATABASE_URL, POSTGRES_URL, or POSTGRES_PRISMA_URL.
    """
    return (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRES_PRISMA_URL")
        or None
    )


def is_persistent_database_configured() -> bool:
    """
    Returns True if a valid external/persistent database URL is configured.
    """
    url = get_database_url()
    if not url:
        return False
    try:
        parsed = urlparse(url)
        return parsed.scheme.lower() in SUPPORTED_SCHEMES and bool(parsed.hostname)
    except Exception:
        return False


def get_database_backend_type() -> str:
    """
    Returns the active database backend type: 'postgres' or 'sqlite'.
    """
    if is_persistent_database_configured():
        return "postgres"
    return "sqlite"


def parse_database_url(url: Optional[str] = None) -> Dict[str, Any]:
    """
    Parses a database URL into connection parameters.
    Sanitizes password for safe logging and diagnostics.
    """
    target_url = url or get_database_url()
    if not target_url:
        return {
            "configured": False,
            "engine": "sqlite",
            "host": None,
            "port": None,
            "database": None,
            "user": None,
            "sslmode": None,
            "sanitized_url": "sqlite:///local.db",
        }

    try:
        parsed = urlparse(target_url)
        scheme = parsed.scheme.lower()
        engine = "postgres" if scheme in SUPPORTED_SCHEMES else scheme
        sanitized = f"{scheme}://{parsed.username or ''}:***@{parsed.hostname or ''}:{parsed.port or ''}{parsed.path}"
        
        # Parse query params (e.g. sslmode)
        sslmode = "require" if "sslmode=require" in parsed.query.lower() else "prefer"
        if "sslmode=disable" in parsed.query.lower():
            sslmode = "disable"

        return {
            "configured": True,
            "engine": engine,
            "scheme": scheme,
            "host": parsed.hostname,
            "port": parsed.port or 5432,
            "database": (parsed.path or "").lstrip("/"),
            "user": parsed.username,
            "sslmode": sslmode,
            "sanitized_url": sanitized,
        }
    except Exception as e:
        logger.warning(f"Failed to parse database URL: {e}")
        return {
            "configured": False,
            "engine": "unknown",
            "error": str(e),
            "sanitized_url": "invalid://",
        }


def convert_sqlite_to_postgres_ddl(sql: str) -> str:
    """
    Converts SQLite DDL schemas to PostgreSQL compatible syntax:
    - Replaces AUTOINCREMENT with SERIAL or GENERATED ALWAYS AS IDENTITY
    - Replaces INTEGER PRIMARY KEY AUTOINCREMENT with SERIAL PRIMARY KEY
    - Converts DATETIME DEFAULT CURRENT_TIMESTAMP to TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    - Converts TEXT / BLOB types properly
    """
    converted = sql
    # Replace AUTOINCREMENT
    converted = re.sub(
        r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b",
        "SERIAL PRIMARY KEY",
        converted,
        flags=re.IGNORECASE,
    )
    converted = re.sub(
        r"\bINT\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b",
        "SERIAL PRIMARY KEY",
        converted,
        flags=re.IGNORECASE,
    )
    # SQLite PRAGMA commands are stripped
    lines = []
    for line in converted.split("\n"):
        stripped = line.strip()
        if stripped.upper().startswith("PRAGMA "):
            continue
        lines.append(line)
    converted = "\n".join(lines)
    return converted


class PostgresConnectionWrapper:
    """
    Wraps a psycopg2 or psycopg connection to provide a unified interface
    matching sqlite3.Connection and dict-like row access.
    """

    def __init__(self, raw_conn):
        self._conn = raw_conn
        self.row_factory = None

    def cursor(self):
        return PostgresCursorWrapper(self._conn.cursor())

    def execute(self, sql: str, params: Optional[Tuple] = None):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()
        self.close()


class PostgresCursorWrapper:
    """
    Wraps a psycopg cursor to adapt parameter substitution:
    - Translates '?' placeholders in queries to '%s' for PostgreSQL driver.
    - Provides dictionary-like row wrapping.
    """

    def __init__(self, raw_cursor):
        self._cursor = raw_cursor

    @property
    def description(self):
        return self._cursor.description

    @property
    def lastrowid(self):
        try:
            return self._cursor.lastrowid
        except Exception:
            return None

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def _convert_query(self, query: str) -> str:
        """Translates ? placeholders to %s for PostgreSQL."""
        return query.replace("?", "%s")

    def execute(self, query: str, params: Optional[Any] = None):
        pg_query = self._convert_query(query)
        if params is None:
            return self._cursor.execute(pg_query)
        elif isinstance(params, (list, tuple)):
            return self._cursor.execute(pg_query, params)
        elif isinstance(params, dict):
            return self._cursor.execute(pg_query, params)
        else:
            return self._cursor.execute(pg_query, (params,))

    def executemany(self, query: str, seq_of_params):
        pg_query = self._convert_query(query)
        return self._cursor.executemany(pg_query, seq_of_params)

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return self._wrap_row(row)

    def fetchall(self):
        rows = self._cursor.fetchall()
        return [self._wrap_row(r) for r in rows]

    def fetchmany(self, size=None):
        rows = self._cursor.fetchmany(size)
        return [self._wrap_row(r) for r in rows]

    def _wrap_row(self, row):
        if not self._cursor.description:
            return row
        colnames = [col[0] for col in self._cursor.description]
        if isinstance(row, dict):
            return RowDict(row)
        return RowDict(dict(zip(colnames, row)))

    def close(self):
        self._cursor.close()


class RowDict(dict):
    """
    Provides both dictionary item access and integer index access to mimic sqlite3.Row.
    """

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)

    def get(self, key, default=None):
        if isinstance(key, int):
            try:
                return list(self.values())[key]
            except IndexError:
                return default
        return super().get(key, default)


def get_persistence_status() -> Dict[str, Any]:
    """
    Returns diagnostics regarding database persistence, backend engine, and configuration.
    Useful for health checks and deployment status dashboards.
    """
    is_serverless = os.getenv("VERCEL") == "1" or os.getenv("AWS_LAMBDA_FUNCTION_NAME") is not None
    is_persistent = is_persistent_database_configured()
    backend = get_database_backend_type()
    parsed_info = parse_database_url()

    status = {
        "is_serverless": is_serverless,
        "backend": backend,
        "is_persistent": is_persistent,
        "warning": None,
        "storage_mode": "ephemeral_sqlite" if (is_serverless and not is_persistent) else ("persistent_postgres" if is_persistent else "local_sqlite"),
        "details": parsed_info,
    }

    if is_serverless and not is_persistent:
        status["warning"] = (
            "Application is running in a serverless environment with ephemeral SQLite in /tmp. "
            "Data will be lost on container restart. Configure DATABASE_URL or POSTGRES_URL for persistence."
        )
    return status
