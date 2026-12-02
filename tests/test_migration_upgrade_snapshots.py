"""Upgrade tests verifying migrations against legacy schema snapshots with sample data (#1143)."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from typing import Dict, Set

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow standalone execution in minimal environments without python-dotenv.
if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from db.migrations import MIGRATIONS, get_applied_migrations, run_migrations  # noqa: E402

SNAPSHOTS_DIR = PROJECT_ROOT / "tests" / "fixtures" / "schema_snapshots"
MANIFEST_PATH = SNAPSHOTS_DIR / "snapshots_manifest.json"


def _introspect_sqlite_schema(db_path: Path) -> Dict[str, Set[str]]:
    """Returns a mapping of table_name -> set of column names for a SQLite database."""
    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        tables = [row[0] for row in cur.fetchall()]
        schema: Dict[str, Set[str]] = {}
        for tbl in tables:
            cur.execute(f"PRAGMA table_info({tbl})")
            schema[tbl] = {col[1] for col in cur.fetchall()}
        return schema
    finally:
        conn.close()


class TestMigrationUpgradeSnapshots(unittest.TestCase):
    """Ensure upgrading populated legacy SQLite snapshots preserves data and matches latest schema."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp_dir:
            fresh_db = Path(tmp_dir) / "fresh_latest.db"
            run_migrations(str(fresh_db))
            cls.fresh_schema = _introspect_sqlite_schema(fresh_db)

    def test_all_snapshot_sql_files_registered_in_manifest(self) -> None:
        sql_files = sorted(p.name for p in SNAPSHOTS_DIR.glob("*.sql"))
        manifest_files = sorted(entry["filename"] for entry in self.manifest.get("snapshots", []))
        self.assertGreaterEqual(len(sql_files), 3)
        self.assertEqual(sql_files, manifest_files)

    def test_upgrade_each_snapshot_to_latest_preserves_schema_and_data(self) -> None:
        expected_versions = [m.version for m in MIGRATIONS]

        for snapshot in self.manifest["snapshots"]:
            filename = snapshot["filename"]
            sql_path = SNAPSHOTS_DIR / filename
            with self.subTest(snapshot=filename):
                self.assertTrue(sql_path.is_file(), f"Missing snapshot file {sql_path}")

                with tempfile.TemporaryDirectory() as tmp_dir:
                    db_path = Path(tmp_dir) / f"upgrade_{filename}.db"
                    conn = sqlite3.connect(str(db_path))
                    try:
                        conn.executescript(sql_path.read_text(encoding="utf-8"))
                        pre_applied = get_applied_migrations(conn.cursor())
                    finally:
                        conn.close()

                    self.assertIn(snapshot["starting_version"], pre_applied)
                    self.assertLess(len(pre_applied), len(expected_versions))

                    # Apply remaining migrations onto the populated legacy snapshot.
                    applied_count = run_migrations(str(db_path))
                    self.assertEqual(applied_count, len(expected_versions) - len(pre_applied))

                    # Running again must be idempotent.
                    self.assertEqual(run_migrations(str(db_path)), 0)

                    # Final schema & version history must match a fresh latest database.
                    upgraded_schema = _introspect_sqlite_schema(db_path)
                    self.assertEqual(set(upgraded_schema.keys()), set(self.fresh_schema.keys()))
                    for table_name, fresh_cols in self.fresh_schema.items():
                        self.assertEqual(
                            upgraded_schema[table_name],
                            fresh_cols,
                            f"{filename}: column mismatch in table '{table_name}' after upgrade",
                        )

                    conn = sqlite3.connect(str(db_path))
                    conn.row_factory = sqlite3.Row
                    try:
                        final_versions = get_applied_migrations(conn.cursor())
                        self.assertEqual(final_versions, expected_versions)

                        cur = conn.cursor()
                        # Verify SQLite integrity & foreign-key consistency.
                        cur.execute("PRAGMA integrity_check")
                        self.assertEqual(cur.fetchone()[0], "ok")
                        cur.execute("PRAGMA foreign_key_check")
                        self.assertEqual(cur.fetchall(), [])

                        # Verify row counts were preserved.
                        for table_name, min_count in snapshot["expected_row_counts"].items():
                            cur.execute(f"SELECT COUNT(*) FROM {table_name}")
                            self.assertEqual(
                                cur.fetchone()[0],
                                min_count,
                                f"{filename}: row count changed in '{table_name}'",
                            )

                        # Verify key sample records & backfilled default values are intact and readable.
                        for check in snapshot["key_record_checks"]:
                            tbl = check["table"]
                            where = check["where"]
                            cur.execute(f"SELECT * FROM {tbl} WHERE {where}")
                            row = cur.fetchone()
                            self.assertIsNotNone(row, f"{filename}: missing sample row {tbl} ({where})")
                            for col_name, expected_val in check["expected"].items():
                                self.assertEqual(row[col_name], expected_val)

                        # Verify JSON payload in analyses remains parseable.
                        cur.execute("SELECT results_json FROM analyses")
                        for row in cur.fetchall():
                            parsed = json.loads(row["results_json"])
                            self.assertIsInstance(parsed, dict)
                    finally:
                        conn.close()


if __name__ == "__main__":
    unittest.main()
