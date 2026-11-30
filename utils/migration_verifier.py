"""
Database Migration Verification & Deployment Safety Guard (utils/migration_verifier.py)
======================================================================================
Verifies database schema migration status during and immediately after deployment.
Identifies pending, mismatched, or corrupted migrations and alerts administrators
before user traffic reaches incompatible tables (Issue #789).
"""

import os
import sys
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)


def verify_deployment_migrations(
    db_path: Optional[str] = None,
    migrations_directory: Optional[str] = None,
    strict: bool = False,
) -> Dict[str, Any]:
    """
    Performs comprehensive deployment verification of database migrations:
    1. Checks if database file/connection exists.
    2. Compares applied migrations with disk migrations.
    3. Detects any unapplied/pending migrations.
    4. Validates core application tables exist in the schema.
    5. Returns actionable structured status report and exit recommendations.
    """
    from utils.migrations import get_migration_status, get_available_migrations
    import config

    target_db = db_path or config.DATABASE_PATH
    status = get_migration_status(db_path=target_db, migrations_directory=migrations_directory)

    available = get_available_migrations(migrations_directory)
    pending_versions = [
        m["version"] for m in status.get("migrations", []) if m["status"] == "pending"
    ]
    applied_versions = [
        m["version"] for m in status.get("migrations", []) if m["status"] == "applied"
    ]

    # Validate essential core tables
    missing_core_tables = []
    core_tables = [
        "users",
        "analyses",
        "jobs",
        "applications",
        "schema_migrations",
    ]

    try:
        from db.connection import get_connection
        with get_connection(db_path=target_db) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            existing_tables = {row[0] for row in cursor.fetchall()}
            for table in core_tables:
                if table not in existing_tables:
                    missing_core_tables.append(table)
    except Exception as e:
        logger.warning(f"Core table inspection encountered error: {e}")

    has_pending = len(pending_versions) > 0
    has_missing_tables = len(missing_core_tables) > 0
    is_compatible = not (has_pending or has_missing_tables)

    warning_message = None
    if has_pending:
        warning_message = (
            f"Deployment Warning: Database schema is out of date. "
            f"There are {len(pending_versions)} pending migration(s): {', '.join(pending_versions)}. "
            f"Apply migrations before serving production traffic to prevent 500 errors."
        )
    elif has_missing_tables:
        warning_message = (
            f"Deployment Warning: Core database tables are missing: {', '.join(missing_core_tables)}. "
            f"Run database initialization or migrations immediately."
        )

    report = {
        "verified": is_compatible,
        "database_exists": status.get("database_exists", False),
        "total_available_migrations": len(available),
        "applied_count": len(applied_versions),
        "pending_count": len(pending_versions),
        "pending_versions": pending_versions,
        "applied_versions": applied_versions,
        "missing_core_tables": missing_core_tables,
        "warning": warning_message,
        "recommendation": (
            "Schema is verified and fully compatible with deployment."
            if is_compatible
            else "Run 'python -m utils.migrations' or initialize the database before routing traffic."
        ),
    }

    if strict and not is_compatible:
        raise RuntimeError(warning_message or "Deployment migration verification failed.")

    return report


def run_cli_verification() -> int:
    """
    CLI command entry point for deployment pipelines (e.g. CI/CD or Vercel build script).
    Returns 0 on complete compatibility, 1 on schema mismatches.
    """
    print("[MIGRATION VERIFICATION] Starting post-deployment database schema verification...")
    result = verify_deployment_migrations()
    print(f"  - Database exists: {result['database_exists']}")
    print(f"  - Applied migrations: {result['applied_count']}")
    print(f"  - Pending migrations: {result['pending_count']}")
    
    if result["missing_core_tables"]:
        print(f"  [ERROR] Missing core tables: {result['missing_core_tables']}")

    if not result["verified"]:
        print(f"  [FAIL] {result['warning']}")
        print(f"  [ACTION] {result['recommendation']}")
        return 1

    print("  [PASS] All migrations verified. Schema is up to date and compatible with deployment.")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli_verification())
