#!/usr/bin/env python3
"""
SQLite Online Backup, Retention, Verification & Restore CLI (#2318)
==================================================================
Provides a consistent, automation-friendly CLI and cron entrypoint built on
Python's SQLite online backup API (`sqlite3.Connection.backup`), configurable
retention cleanup, and mandatory pre-restore `PRAGMA integrity_check`.

Usage:
    python3 scripts/sqlite_backup.py backup [--db PATH] [--backup-dir DIR]
    python3 scripts/sqlite_backup.py verify <backup> [--strict-schema]
    python3 scripts/sqlite_backup.py restore <backup> [--db PATH] [--backup-dir DIR]
    python3 scripts/sqlite_backup.py prune [--retention-days 7] [--keep 3] [--dry-run]
    python3 scripts/sqlite_backup.py list [--backup-dir DIR]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Sequence

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config  # noqa: E402
from utils.backup_restoration import (  # noqa: E402
    BackupRestorationError,
    create_sqlite_online_backup,
    list_available_backups,
    restore_database_from_backup,
    validate_backup_file,
)
from utils.backup_retention import (  # noqa: E402
    get_retention_config,
    prune_expired_backups,
)


def _sync_config_paths(db_path: Optional[str], backup_dir: Optional[str]) -> None:
    if db_path:
        config.DATABASE_PATH = Path(db_path).resolve()
    if backup_dir:
        resolved_bdir = str(Path(backup_dir).resolve())
        config.BACKUP_DIR = Path(resolved_bdir)
        os.makedirs(resolved_bdir, exist_ok=True)


def _emit(payload: Dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, default=str))


def cmd_backup(args: argparse.Namespace) -> int:
    _sync_config_paths(args.db, args.backup_dir)
    result = create_sqlite_online_backup(
        destination_path=args.output,
        db_path=args.db,
        backup_dir=args.backup_dir,
        verify=True,
        require_mandatory_tables=args.strict_schema,
    )

    prune_result = None
    if not args.no_prune:
        prune_result = prune_expired_backups(
            retention_days=args.retention_days,
            min_preserved=args.keep,
            max_backups=args.max_backups,
            dry_run=args.dry_run,
            backup_dir=args.backup_dir or os.path.dirname(result["backup_path"]),
        )
    result["prune"] = prune_result

    if args.json:
        _emit(result, True)
    else:
        print(
            f"Backup created: {result['backup_path']} "
            f"({result['size_bytes']} bytes, PRAGMA integrity_check=ok)"
        )
        if prune_result is not None:
            print(
                f"Retention cleanup: deleted={prune_result['deleted_count']} "
                f"(retention_days={prune_result['retention_days']}, "
                f"keep={prune_result['min_preserved']})"
            )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    _sync_config_paths(None, args.backup_dir)
    target = args.backup
    if not os.path.exists(target) and args.backup_dir:
        candidate = os.path.join(args.backup_dir, os.path.basename(target))
        if os.path.exists(candidate):
            target = candidate

    result = validate_backup_file(
        target,
        require_mandatory_tables=args.strict_schema,
    )
    if args.json:
        _emit(result, True)
    else:
        if result["valid"]:
            print(f"VERIFIED: {result['path']} (PRAGMA integrity_check=ok, tables={len(result['tables'])})")
        else:
            print(f"FAILED: {target} -> {'; '.join(result['errors'])}", file=sys.stderr)
    return 0 if result["valid"] else 1


def cmd_restore(args: argparse.Namespace) -> int:
    _sync_config_paths(args.db, args.backup_dir)
    result = restore_database_from_backup(
        backup_identifier=args.backup,
        admin_user=args.actor,
        db_path=args.db,
        backup_dir=args.backup_dir,
        require_mandatory_tables=args.strict_schema,
    )
    if args.json:
        _emit(result, True)
    else:
        print(
            f"Restored database from {result['backup_path']} "
            f"(safety snapshot: {result['safety_snapshot_path']})"
        )
    return 0


def cmd_prune(args: argparse.Namespace) -> int:
    _sync_config_paths(args.db, args.backup_dir)
    result = prune_expired_backups(
        retention_days=args.retention_days,
        min_preserved=args.keep,
        max_backups=args.max_backups,
        dry_run=args.dry_run,
        backup_dir=args.backup_dir,
    )
    if args.json:
        _emit(result, True)
    else:
        print(
            f"Pruned {result['deleted_count']} backup(s) "
            f"(dry_run={result['dry_run']}, retention_days={result['retention_days']}, "
            f"keep={result['min_preserved']})"
        )
    return 0 if result.get("failed_count", 0) == 0 else 1


def cmd_list(args: argparse.Namespace) -> int:
    _sync_config_paths(None, args.backup_dir)
    backups = list_available_backups(backup_dir=args.backup_dir)
    if args.json:
        _emit({"count": len(backups), "backups": backups}, True)
    else:
        print(f"Found {len(backups)} backup(s):")
        for item in backups:
            print(f"  - {item['filename']} ({item['size_kb']} KB, {item['modified_time_str']})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    cfg = get_retention_config()
    parser = argparse.ArgumentParser(
        description="SQLite online backup, retention cleanup, integrity verification, and restore CLI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_backup = sub.add_parser("backup", help="Create a consistent online SQLite backup and prune expired backups.")
    p_backup.add_argument("--db", default=None, help="Path to source SQLite database (defaults to config.DATABASE_PATH).")
    p_backup.add_argument("--backup-dir", default=None, help="Directory for backups (defaults to config.BACKUP_DIR).")
    p_backup.add_argument("--output", default=None, help="Explicit output backup file path.")
    p_backup.add_argument("--retention-days", type=int, default=None, help=f"Retention age in days (default: {cfg['retention_days']}).")
    p_backup.add_argument("--keep", type=int, default=None, help=f"Minimum recent backups to always keep (default: {cfg['min_preserved']}).")
    p_backup.add_argument("--max-backups", type=int, default=None, help=f"Optional max backups cap (default: {cfg['max_backups']}).")
    p_backup.add_argument("--no-prune", action="store_true", help="Skip retention pruning after backup.")
    p_backup.add_argument("--dry-run", action="store_true", help="Simulate retention pruning without deleting old backups.")
    p_backup.add_argument("--strict-schema", action="store_true", help="Require core app tables in backup verification.")
    p_backup.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_verify = sub.add_parser("verify", help="Verify a SQLite backup using header and PRAGMA integrity_check.")
    p_verify.add_argument("backup", help="Backup filename or path to verify.")
    p_verify.add_argument("--backup-dir", default=None, help="Backup directory for relative filenames.")
    p_verify.add_argument("--strict-schema", action="store_true", help="Require core app tables.")
    p_verify.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_restore = sub.add_parser("restore", help="Verify PRAGMA integrity_check then restore database using online backup API.")
    p_restore.add_argument("backup", help="Backup filename or path to restore from.")
    p_restore.add_argument("--db", default=None, help="Target SQLite database path (defaults to config.DATABASE_PATH).")
    p_restore.add_argument("--backup-dir", default=None, help="Backup directory for safety snapshot and lookup.")
    p_restore.add_argument("--actor", default="cli", help="Administrator or operator name for audit logs.")
    p_restore.add_argument("--strict-schema", action="store_true", help="Require core app tables before replacing DB.")
    p_restore.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_prune = sub.add_parser("prune", help="Delete expired backups according to configurable retention.")
    p_prune.add_argument("--db", default=None, help="Active DB path protected from deletion.")
    p_prune.add_argument("--backup-dir", default=None, help="Backup directory to prune.")
    p_prune.add_argument("--retention-days", type=int, default=None, help=f"Retention age in days (default: {cfg['retention_days']}).")
    p_prune.add_argument("--keep", type=int, default=None, help=f"Minimum recent backups to preserve (default: {cfg['min_preserved']}).")
    p_prune.add_argument("--max-backups", type=int, default=None, help=f"Optional max backups cap (default: {cfg['max_backups']}).")
    p_prune.add_argument("--dry-run", action="store_true", help="List expired backups without deleting.")
    p_prune.add_argument("--json", action="store_true", help="Emit JSON output.")

    p_list = sub.add_parser("list", help="List available SQLite backups.")
    p_list.add_argument("--backup-dir", default=None, help="Backup directory to list.")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dispatch = {
            "backup": cmd_backup,
            "verify": cmd_verify,
            "restore": cmd_restore,
            "prune": cmd_prune,
            "list": cmd_list,
        }
        return dispatch[args.command](args)
    except BackupRestorationError as exc:
        if getattr(args, "json", False):
            _emit({"success": False, "error": str(exc)}, True)
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
