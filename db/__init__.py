"""
Database Package (db)
=====================
Modular domain repositories for database access, schema migrations, and connection helpers.
"""

from db.connection import (
    DatabaseConfigurationError,
    DatabaseConnectionError,
    connect_service_db,
    create_connection,
    get_connection,
    get_database_backend_type,
    get_db_connection,
    get_table_columns,
    is_integrity_error,
    is_postgres_connection,
    list_tables,
    table_exists,
    transaction,
    validate_database_url,
)
from db.migrations import (
    MIGRATIONS,
    ensure_migration_table,
    get_applied_migrations,
    init_db,
    run_migrations,
)
from db import (
    analyses,
    coding_practice,
    cohorts,
    connection,
    interviews,
    migrations,
    reports,
    streaks,
    system,
    tracker,
    users,
)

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
    "validate_database_url",
    "MIGRATIONS",
    "init_db",
    "run_migrations",
    "ensure_migration_table",
    "get_applied_migrations",
    "connection",
    "migrations",
    "users",
    "analyses",
    "interviews",
    "tracker",
    "coding_practice",
    "reports",
    "streaks",
    "cohorts",
    "system",
]
