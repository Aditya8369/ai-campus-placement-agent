"""
Unit & CLI tests for Issue #2318: SQLite Online Backup, Configurable Retention,
and Pre-Restore PRAGMA integrity_check Verification.
"""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from utils.backup_restoration import (  # noqa: E402
    BackupRestorationError,
    create_sqlite_online_backup,
    restore_database_from_backup,
    validate_backup_file,
)
from utils.backup_retention import (  # noqa: E402
    evaluate_backup_retention,
    get_retention_config,
    prune_expired_backups,
)

CLI_SCRIPT = str(REPO_ROOT / "scripts" / "sqlite_backup.py")


def _init_sample_db(db_path: str, rows: int = 3) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, name TEXT, email TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS analyses (id TEXT PRIMARY KEY, company TEXT, score INTEGER)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS interviews (id TEXT PRIMARY KEY, analysis_id TEXT)"
    )
    conn.execute("DELETE FROM users")
    conn.execute("DELETE FROM analyses")
    for idx in range(rows):
        conn.execute(
            "INSERT INTO users (id, name, email) VALUES (?, ?, ?)",
            (f"u_{idx}", f"Student {idx}", f"student{idx}@example.edu"),
        )
        conn.execute(
            "INSERT INTO analyses (id, company, score) VALUES (?, ?, ?)",
            (f"a_{idx}", f"Company_{idx}", 70 + idx),
        )
    conn.commit()
    conn.close()


class TestSqliteOnlineBackupRestore2318(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.db_path = str(self.tmp_dir / "student_data.db")
        self.backup_dir = str(self.tmp_dir / "backups")
        os.makedirs(self.backup_dir, exist_ok=True)
        _init_sample_db(self.db_path, rows=3)

        self._orig_db = config.DATABASE_PATH
        self._orig_bdir = getattr(config, "BACKUP_DIR", None)
        config.DATABASE_PATH = Path(self.db_path)
        config.BACKUP_DIR = Path(self.backup_dir)

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db
        if self._orig_bdir is not None:
            config.BACKUP_DIR = self._orig_bdir
        self._tmp.cleanup()

    def test_online_backup_captures_committed_wal_data_while_writer_is_open(self) -> None:
        # Hold an open WAL connection with a newly committed write and uncommitted transaction
        writer = sqlite3.connect(self.db_path)
        writer.execute("PRAGMA journal_mode = WAL")
        writer.execute(
            "INSERT INTO analyses (id, company, score) VALUES (?, ?, ?)",
            ("a_live_wal", "Acme Corp", 95),
        )
        writer.commit()
        # Start an uncommitted write in the same connection; online backup must isolate it
        writer.execute(
            "INSERT INTO analyses (id, company, score) VALUES (?, ?, ?)",
            ("a_uncommitted", "Uncommitted", 10),
        )
        try:
            backup_res = create_sqlite_online_backup(
                db_path=self.db_path,
                backup_dir=self.backup_dir,
                verify=True,
                require_mandatory_tables=True,
            )
        finally:
            writer.rollback()
            writer.close()

        self.assertTrue(backup_res["success"])
        self.assertTrue(backup_res["integrity_ok"])
        self.assertTrue(os.path.exists(backup_res["backup_path"]))

        check_conn = sqlite3.connect(backup_res["backup_path"])
        ok_row = check_conn.execute("PRAGMA integrity_check").fetchone()
        ids = {r[0] for r in check_conn.execute("SELECT id FROM analyses").fetchall()}
        check_conn.close()

        self.assertEqual(ok_row[0].lower(), "ok")
        self.assertIn("a_live_wal", ids)
        self.assertNotIn("a_uncommitted", ids)
        self.assertEqual(len(ids), 4)

    def test_configurable_retention_deletes_expired_and_honors_min_and_max(self) -> None:
        now = time.time()
        ages_days = [0, 2, 5, 10, 20]
        paths = []
        for idx, age in enumerate(ages_days):
            bpath = os.path.join(self.backup_dir, f"retention_{idx}_{age}d.db")
            _init_sample_db(bpath, rows=1)
            mtime = now - (age * 86400)
            os.utime(bpath, (mtime, mtime))
            paths.append(bpath)

        # Configure via environment variables
        with patch.dict(
            os.environ,
            {
                "BACKUP_RETENTION_DAYS": "7",
                "BACKUP_MIN_PRESERVED": "2",
                "BACKUP_MAX_BACKUPS": "4",
            },
        ):
            cfg = get_retention_config()
            self.assertEqual(cfg["retention_days"], 7)
            self.assertEqual(cfg["min_preserved"], 2)
            self.assertEqual(cfg["max_backups"], 4)

            eval_info = evaluate_backup_retention(backup_dir=self.backup_dir)
            self.assertEqual(eval_info["total_backups_found"], 5)
            # 10d and 20d exceed retention_days=7 (and 20d exceeds max_backups=4)
            self.assertEqual(eval_info["expired_count"], 2)

            prune_res = prune_expired_backups(dry_run=False, backup_dir=self.backup_dir)
            self.assertEqual(prune_res["deleted_count"], 2)

        # Recent 0d, 2d, 5d remain; expired 10d and 20d removed; live DB intact
        self.assertTrue(os.path.exists(paths[0]))
        self.assertTrue(os.path.exists(paths[1]))
        self.assertTrue(os.path.exists(paths[2]))
        self.assertFalse(os.path.exists(paths[3]))
        self.assertFalse(os.path.exists(paths[4]))
        self.assertTrue(os.path.exists(self.db_path))

    def test_restore_verifies_pragma_integrity_check_before_replacing_database(self) -> None:
        # 1. Corrupt non-SQLite file must fail validation before touching live DB
        corrupt_path = os.path.join(self.backup_dir, "corrupt_header.db")
        with open(corrupt_path, "wb") as fh:
            fh.write(b"CORRUPT_BACKUP_PAYLOAD" * 20)

        with self.assertRaises(BackupRestorationError):
            restore_database_from_backup(
                corrupt_path,
                db_path=self.db_path,
                backup_dir=self.backup_dir,
            )

        # 2. Valid SQLite 16-byte header with damaged page/B-tree data fails PRAGMA integrity_check
        btree_corrupt = os.path.join(self.backup_dir, "corrupt_btree.db")
        _init_sample_db(btree_corrupt, rows=20)
        raw = bytearray(Path(btree_corrupt).read_bytes())
        # Corrupt page 1 B-tree header / cell pointer array right after the 100-byte file header
        for i in range(100, min(len(raw), 350)):
            raw[i] ^= 0xFF
        Path(btree_corrupt).write_bytes(bytes(raw))

        val = validate_backup_file(btree_corrupt, require_mandatory_tables=False)
        self.assertFalse(val["valid"])
        self.assertFalse(val["integrity_ok"])
        self.assertTrue(any("integrity" in err.lower() or "sqlite" in err.lower() or "malformed" in err.lower() for err in val["errors"]))

        with self.assertRaises(BackupRestorationError):
            restore_database_from_backup(
                btree_corrupt,
                db_path=self.db_path,
                backup_dir=self.backup_dir,
                require_mandatory_tables=False,
            )

        # Live database must still contain original 3 rows untouched
        live_conn = sqlite3.connect(self.db_path)
        count = live_conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        live_conn.close()
        self.assertEqual(count, 3)

    def test_cli_backup_verify_prune_and_restore_round_trip(self) -> None:
        # Step 1: Create an initial consistent backup via CLI
        env = dict(os.environ)
        env["FLASK_SECRET_KEY"] = "test-secret-key-for-sqlite-backup-cli-2318"
        backup_proc = subprocess.run(
            [
                sys.executable,
                CLI_SCRIPT,
                "backup",
                "--db",
                self.db_path,
                "--backup-dir",
                self.backup_dir,
                "--strict-schema",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(backup_proc.returncode, 0, backup_proc.stderr or backup_proc.stdout)
        backup_payload = json.loads(backup_proc.stdout)
        self.assertTrue(backup_payload["success"])
        self.assertTrue(backup_payload["integrity_ok"])
        backup_file = backup_payload["backup_path"]

        # Step 2: Verify backup explicitly via CLI
        verify_proc = subprocess.run(
            [
                sys.executable,
                CLI_SCRIPT,
                "verify",
                backup_file,
                "--strict-schema",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(verify_proc.returncode, 0, verify_proc.stderr or verify_proc.stdout)
        self.assertTrue(json.loads(verify_proc.stdout)["integrity_ok"])

        # Step 3: Simulate accidental data loss / bad migration on live DB
        conn = sqlite3.connect(self.db_path)
        conn.execute("DELETE FROM analyses")
        conn.execute("DELETE FROM users")
        conn.commit()
        conn.close()

        # Confirm corrupt CLI restore candidate fails exit code 1 before replacing DB
        bad_path = os.path.join(self.backup_dir, "bad_cli.db")
        with open(bad_path, "wb") as fh:
            fh.write(b"NOT_SQLITE" * 20)
        bad_restore = subprocess.run(
            [
                sys.executable,
                CLI_SCRIPT,
                "restore",
                bad_path,
                "--db",
                self.db_path,
                "--backup-dir",
                self.backup_dir,
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertNotEqual(bad_restore.returncode, 0)

        # Step 4: Restore from verified backup via CLI
        restore_proc = subprocess.run(
            [
                sys.executable,
                CLI_SCRIPT,
                "restore",
                backup_file,
                "--db",
                self.db_path,
                "--backup-dir",
                self.backup_dir,
                "--strict-schema",
                "--json",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(restore_proc.returncode, 0, restore_proc.stderr or restore_proc.stdout)
        restore_payload = json.loads(restore_proc.stdout)
        self.assertTrue(restore_payload["success"])
        self.assertTrue(os.path.exists(restore_payload["safety_snapshot_path"]))

        # Step 5: Verify all 3 original records and PRAGMA integrity_check are restored
        restored_conn = sqlite3.connect(self.db_path)
        integrity = restored_conn.execute("PRAGMA integrity_check").fetchone()[0]
        analyses_count = restored_conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        users_count = restored_conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        restored_conn.close()

        self.assertEqual(integrity.lower(), "ok")
        self.assertEqual(analyses_count, 3)
        self.assertEqual(users_count, 3)


if __name__ == "__main__":
    unittest.main()
