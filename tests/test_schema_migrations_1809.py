"""Tests for schema_version tracking, ordered transactional migrations, rollback, and fixture upgrades (#1809)."""

import importlib.util
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

HAS_REAL_FLASK = importlib.util.find_spec("flask") is not None

if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_mod = types.ModuleType("dotenv")
    dotenv_mod.load_dotenv = lambda *args, **kwargs: None
    sys.modules["dotenv"] = dotenv_mod

import config
from db.migrations import (
    MIGRATIONS,
    Migration,
    MigrationError,
    get_current_schema_version,
    get_schema_version_history,
    run_migrations,
)
from utils.migrations import get_available_migrations, run_database_migrations

LEGACY_FIXTURE_SQL = PROJECT_ROOT / "tests" / "fixtures" / "schema_snapshots" / "v001_legacy_core.sql"


class SchemaVersionMigrationsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_1809.db"

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_schema_version_records_all_applied_versions_in_order(self) -> None:
        applied = run_migrations(str(self.db_path))
        self.assertEqual(applied, len(MIGRATIONS))

        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'"
            )
            self.assertIsNotNone(cur.fetchone(), "schema_version table must exist")
            history = get_schema_version_history(cur)
        finally:
            conn.close()

        self.assertEqual([h["version"] for h in history], [m.version for m in MIGRATIONS])
        self.assertEqual(get_current_schema_version(str(self.db_path)), MIGRATIONS[-1].version)
        self.assertEqual(history[-1]["version_num"], 21)

    def test_numbered_sql_scripts_run_in_numeric_order_inside_transactions(self) -> None:
        mig_dir = Path(self._tmpdir.name) / "sql_migs"
        mig_dir.mkdir()

        # Intentionally include 2_ and 10_ alongside 001_ to verify numeric sorting (2 before 10).
        (mig_dir / "001_init.sql").write_text(
            "CREATE TABLE mig_log (step INTEGER NOT NULL);", encoding="utf-8"
        )
        (mig_dir / "2_second.sql").write_text(
            "INSERT INTO mig_log (step) VALUES (2);", encoding="utf-8"
        )
        (mig_dir / "10_tenth.sql").write_text(
            "INSERT INTO mig_log (step) VALUES (10); ALTER TABLE mig_log ADD COLUMN note TEXT;",
            encoding="utf-8",
        )

        discovered = [m["filename"] for m in get_available_migrations(str(mig_dir))]
        self.assertEqual(discovered, ["001_init.sql", "2_second.sql", "10_tenth.sql"])

        res = run_database_migrations(db_path=str(self.db_path), migrations_directory=str(mig_dir))
        self.assertEqual(res["applied_versions"], ["001_init", "2_second", "10_tenth"])

        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute("SELECT step FROM mig_log ORDER BY rowid ASC")
            self.assertEqual([r[0] for r in cur.fetchall()], [2, 10])
            cur.execute("SELECT version, version_num FROM schema_version ORDER BY version_num ASC")
            self.assertEqual(
                cur.fetchall(),
                [("001_init", 1), ("2_second", 2), ("10_tenth", 10)],
            )
        finally:
            conn.close()

    def test_failed_multi_statement_migration_rolls_back_completely_and_raises_clear_error(self) -> None:
        mig_dir = Path(self._tmpdir.name) / "failing_migs"
        mig_dir.mkdir()

        (mig_dir / "001_base.sql").write_text(
            "CREATE TABLE safe_base (id INTEGER PRIMARY KEY);", encoding="utf-8"
        )
        (mig_dir / "002_partial_fail.sql").write_text(
            "CREATE TABLE must_not_persist (id INTEGER PRIMARY KEY);\nTHIS IS INVALID SQL SYNTAX;",
            encoding="utf-8",
        )

        with self.assertRaises(MigrationError) as ctx:
            run_database_migrations(db_path=str(self.db_path), migrations_directory=str(mig_dir))

        self.assertIn("002_partial_fail", str(ctx.exception))
        self.assertIn("rolled back", str(ctx.exception).lower())

        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )
            tables = {r[0] for r in cur.fetchall()}
            self.assertIn("safe_base", tables)
            self.assertNotIn("must_not_persist", tables)

            cur.execute("SELECT version FROM schema_version ORDER BY version_num")
            self.assertEqual([r[0] for r in cur.fetchall()], ["001_base"])
        finally:
            conn.close()

    def test_registry_migration_failure_rolls_back_and_stops_cleanly(self) -> None:
        def _ok_step(cursor):
            cursor.execute("CREATE TABLE step_one (id INT)")

        def _broken_step(cursor):
            cursor.execute("CREATE TABLE broken_partial (id INT)")
            raise sqlite3.OperationalError("simulated column conflict")

        broken_registry = [
            Migration("001_good", "Good initial table", _ok_step),
            Migration("002_bad", "Broken step", _broken_step),
        ]

        with patch("db.migrations.MIGRATIONS", broken_registry):
            with self.assertRaises(MigrationError) as ctx:
                run_migrations(str(self.db_path))

        self.assertIn("002_bad", str(ctx.exception))
        self.assertIn("rolled back", str(ctx.exception).lower())

        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = {r[0] for r in cur.fetchall()}
            self.assertIn("step_one", tables)
            self.assertNotIn("broken_partial", tables)
            self.assertEqual(get_current_schema_version(str(self.db_path)), "001_good")
        finally:
            conn.close()

    def test_old_fixture_database_migrates_to_latest_schema_version(self) -> None:
        self.assertTrue(LEGACY_FIXTURE_SQL.is_file(), f"Missing fixture: {LEGACY_FIXTURE_SQL}")
        conn = sqlite3.connect(str(self.db_path))
        try:
            conn.executescript(LEGACY_FIXTURE_SQL.read_text(encoding="utf-8"))
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_version'")
            self.assertIsNone(cur.fetchone(), "Legacy fixture should not have schema_version yet")
        finally:
            conn.close()

        applied_now = run_migrations(str(self.db_path))
        self.assertEqual(applied_now, len(MIGRATIONS) - 1)
        self.assertEqual(get_current_schema_version(str(self.db_path)), MIGRATIONS[-1].version)

        conn = sqlite3.connect(str(self.db_path))
        try:
            cur = conn.cursor()
            cur.execute("PRAGMA table_info(student_profiles)")
            profile_cols = {row[1] for row in cur.fetchall()}
            self.assertIn("grade_scale", profile_cols)
            self.assertIn("backlogs", profile_cols)
            self.assertIn("college", profile_cols)

            history = get_schema_version_history(cur)
            self.assertEqual([h["version"] for h in history], [m.version for m in MIGRATIONS])
        finally:
            conn.close()

    @unittest.skipUnless(HAS_REAL_FLASK, "Startup create_app test runs when Flask is installed")
    def test_startup_stops_app_with_clear_error_on_failed_migration(self) -> None:
        from routes import create_app

        mig_dir = Path(self._tmpdir.name) / "startup_fail"
        mig_dir.mkdir()
        (mig_dir / "001_bad_startup.sql").write_text("INVALID STARTUP SQL;", encoding="utf-8")

        with self.assertRaises(RuntimeError) as ctx:
            create_app({"DATABASE_PATH": str(self.db_path), "MIGRATIONS_DIR": str(mig_dir)})
        self.assertIn("Startup aborted", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
