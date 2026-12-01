"""
Database Connection & Transaction Manager (db/connection.py)
============================================================
Centralizes connection creation, row factory configuration, commit/rollback
transaction handling, resource cleanup, and PostgreSQL / SQLite backend
abstraction (Issues #786, #927).
"""

from contextlib import contextmanager
import logging
import os
import sqlite3
from typing import Any, Generator, Optional

import config
from utils.persistent_db import (
    DatabaseConfigurationError,
    DatabaseConnectionError,
    POSTGRES_SCHEMES,
    SQLITE_SCHEMES,
    connect_postgres,
    get_database_backend_type,
    get_database_url,
    get_table_columns,
    is_integrity_error,
    is_persistent_database_configured,
    is_postgres_connection,
    list_tables,
    parse_sqlite_url,
    table_exists,
    validate_database_url,
)

logger = logging.getLogger(__name__)


def _is_url_string(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    lower = value.strip().lower()
    return any(lower.startswith(f"{scheme}://") for scheme in POSTGRES_SCHEMES + SQLITE_SCHEMES) or lower.startswith("sqlite:")


def create_connection(db_path: Optional[str] = None) -> Any:
    """
    Creates and configures a new database connection.
    - If `db_path` is a database URL (`postgresql://`, `postgres://`, `sqlite://`), connects using that URL.
    - If `db_path` is omitted (or matches default `config.DATABASE_PATH`) and `DATABASE_URL` / `POSTGRES_URL`
      is configured, connects to PostgreSQL (or SQLite URI) accordingly.
    - Otherwise, opens local SQLite with WAL mode, busy timeout, and foreign keys enabled.
    - Raises DatabaseConnectionError / DatabaseConfigurationError with clear, credential-safe messages
      when a configured connection cannot be established.
    """
    default_db_path = getattr(config, "DATABASE_PATH", None)
    target_path: Any = default_db_path

    # Explicit database URL passed directly to create_connection()
    if db_path and _is_url_string(str(db_path)):
        url_str = str(db_path).strip()
        info = validate_database_url(url_str)
        if info["engine"] == "postgres":
            return connect_postgres(url_str)
        target_path = info["path"]
    else:
        # Check environment/config DATABASE_URL when caller didn't override with an isolated file path
        is_default_target = db_path is None or (
            default_db_path is not None and str(db_path) == str(default_db_path)
        )
        env_url = get_database_url() if is_default_target else None
        if env_url:
            info = validate_database_url(env_url)
            if info["engine"] == "postgres":
                if is_persistent_database_configured():
                    return connect_postgres(env_url)
            elif info["engine"] == "sqlite":
                target_path = info["path"]
        elif db_path is not None:
            target_path = db_path

    if target_path is None:
        target_path = "placement_agent.db"

    try:
        try:
            from utils.performance_monitor import MonitoredConnection
            conn = sqlite3.connect(target_path, timeout=10.0, factory=MonitoredConnection)
        except Exception:
            conn = sqlite3.connect(target_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    except sqlite3.Error as exc:
        raise DatabaseConnectionError(
            f"Failed to connect to SQLite database at '{target_path}': {exc}"
        ) from exc


@contextmanager
def get_connection(
    db_path: Optional[str] = None
) -> Generator[Any, None, None]:
    """
    Context manager that yields an active database connection and guarantees
    cleanup upon exit.
    """
    conn = create_connection(db_path)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(
    db_path: Optional[str] = None
) -> Generator[Any, None, None]:
    """
    Context manager that executes statements inside an atomic transaction.
    - Automatically commits on successful completion.
    - Automatically rolls back on any uncaught exception.
    - Yields a cursor for executing queries.
    """
    with get_connection(db_path) as conn:
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.debug(f"Transaction rolled back due to error: {e}")
            raise e


def get_db_connection(
    db_path: Optional[str] = None
) -> Any:
    """
    Compatibility helper returning an open database connection (SQLite or PostgreSQL).
    Preserved for callers that manage connection lifecycles directly.
    """
    return create_connection(db_path)


def connect_service_db(
    db_path: Optional[str] = None,
    default_path: Optional[str] = None,
) -> Any:
    """
    Helper for feature services that traditionally define a module-level DB_PATH.
    - When DATABASE_URL points to PostgreSQL and the service DB_PATH has not been
      overridden (e.g., by an isolated unit test), connects to PostgreSQL.
    - Otherwise opens the service's local SQLite file with sqlite3.Row enabled.
    """
    is_overridden = (
        db_path is not None
        and default_path is not None
        and str(db_path) != str(default_path)
    )
    if not is_overridden and is_persistent_database_configured():
        return create_connection(None)

    target = db_path or default_path or getattr(config, "DATABASE_PATH", "placement_agent.db")
    if str(target) != ":memory:":
        os.makedirs(os.path.dirname(os.path.abspath(str(target))), exist_ok=True)
    conn = sqlite3.connect(target, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


__all__ = [
    "DatabaseConfigurationError",
    "DatabaseConnectionError",
    "connect_service_db",
    "create_connection",
    "get_connection",
    "transaction",
    "get_db_connection",
    "get_database_backend_type",
    "is_postgres_connection",
    "is_integrity_error",
    "table_exists",
    "get_table_columns",
    "list_tables",
    "parse_sqlite_url",
    "validate_database_url",
]
