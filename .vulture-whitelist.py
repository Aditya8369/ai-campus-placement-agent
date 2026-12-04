"""Vulture false-positive allowlist for framework hooks, WSGI config, and dynamic exports (#1144).

Vulture parses Python AST to detect unused symbols without executing this file.
Using a local ``_Allowlist`` instance avoids undefined-name errors (F821) in flake8.
See docs/DEAD_CODE_AND_DEPENDENCIES.md for guidelines on adding or pruning entries.
"""


class _Allowlist:
    """Attribute sink whose member accesses signal intentional external usage to Vulture."""

    def __getattr__(self, name: str) -> object:
        return self if name else self


_ref = _Allowlist()

# Gunicorn configuration globals & lifecycle hook (gunicorn.conf.py, invoked by Gunicorn CLI)
_ref.backlog
_ref.bind
_ref.workers
_ref.worker_class
_ref.worker_connections
_ref.timeout
_ref.keepalive
_ref.accesslog
_ref.errorlog
_ref.loglevel
_ref.proc_name
_ref.on_starting

# Config flags & environment constants consumed conditionally or by deployment tooling (config.py)
_ref.DEV_DATABASE_PATH
_ref.MAX_FILE_SIZE_BYTES
_ref.PII_REDACTION_ENABLED

# Agent module reference patched in tests/test_grounding_checker.py
_ref.config

# Backwards-compatibility re-export facades (db/connection.py, db/tracker.py)
_ref.DatabaseConfigurationError
_ref.get_database_backend_type
_ref.get_table_columns
_ref.is_integrity_error
_ref.is_postgres_connection
_ref.list_tables
_ref.parse_sqlite_url
_ref.table_exists
