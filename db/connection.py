"""
Database Connection & Transaction Manager (db/connection.py)
============================================================
Centralizes connection creation, row factory configuration, commit/rollback
transaction handling, resource cleanup, and persistent serverless backend
integration (Issue #786).
"""

from contextlib import contextmanager
import logging
import sqlite3
from typing import Generator, Optional, Any

import config

logger = logging.getLogger(__name__)


def create_connection(db_path: Optional[str] = None) -> Any:
    """
    Creates and configures a new database connection.
    - If a persistent database URL (PostgreSQL) is configured via `DATABASE_URL` or `POSTGRES_URL`,
      connects via the persistent PostgreSQL driver adapter.
    - Otherwise, falls back to local/ephemeral SQLite with WAL mode, busy timeout, and foreign keys.
    - Sets row_factory for dictionary-like column access.
    - Uses MonitoredConnection to safely record query latency metrics when available.
    """
    # Check for external persistent database configuration
    try:
        from utils.persistent_db import is_persistent_database_configured, get_database_url, PostgresConnectionWrapper
        if is_persistent_database_configured() and not db_path:
            db_url = get_database_url()
            try:
                import psycopg2
                raw_conn = psycopg2.connect(db_url)
                return PostgresConnectionWrapper(raw_conn)
            except ImportError:
                try:
                    import psycopg
                    raw_conn = psycopg.connect(db_url)
                    return PostgresConnectionWrapper(raw_conn)
                except Exception as pg_err:
                    logger.warning(f"PostgreSQL driver import failed ({pg_err}); falling back to SQLite.")
            except Exception as conn_err:
                logger.error(f"Failed to connect to persistent PostgreSQL ({conn_err}); falling back to SQLite.")
    except Exception as e:
        logger.debug(f"Persistent database check encountered non-fatal error: {e}")

    target_path = db_path or config.DATABASE_PATH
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



@contextmanager
def get_connection(
    db_path: Optional[str] = None
) -> Generator[sqlite3.Connection, None, None]:
    """
    Context manager that yields an active SQLite connection and guarantees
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
) -> Generator[sqlite3.Cursor, None, None]:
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
) -> sqlite3.Connection:
    """
    Compatibility helper returning an open SQLite connection.
    Preserved for callers that manage connection lifecycles directly.
    """
    return create_connection(db_path)
