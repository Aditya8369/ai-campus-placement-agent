"""
Tests for Serverless Database Persistence (Issue #786)
=====================================================
Validates persistent database configuration detection, PostgreSQL connection
adapter, query placeholder conversion, row wrapper, and SQLite fallback.
"""

import os
import unittest
from unittest.mock import MagicMock, patch

from utils.persistent_db import (
    get_database_url,
    is_persistent_database_configured,
    get_database_backend_type,
    parse_database_url,
    convert_sqlite_to_postgres_ddl,
    PostgresCursorWrapper,
    PostgresConnectionWrapper,
    RowDict,
    get_persistence_status,
)
import db.connection as db_conn


class TestServerlessDatabasePersistence(unittest.TestCase):
    """Test suite for serverless persistent database functionality."""

    def setUp(self):
        self.original_env = os.environ.copy()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.original_env)

    def test_default_sqlite_detection(self):
        """When DATABASE_URL and POSTGRES_URL are unset, engine is sqlite."""
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("POSTGRES_URL", None)
        os.environ.pop("POSTGRES_PRISMA_URL", None)

        self.assertIsNone(get_database_url())
        self.assertFalse(is_persistent_database_configured())
        self.assertEqual(get_database_backend_type(), "sqlite")

        status = get_persistence_status()
        self.assertEqual(status["backend"], "sqlite")
        self.assertFalse(status["is_persistent"])

    def test_postgres_url_detection(self):
        """When DATABASE_URL or POSTGRES_URL is set, engine is postgres."""
        test_url = "postgresql://user:pass@ep-cool.neon.tech:5432/neondb?sslmode=require"
        os.environ["DATABASE_URL"] = test_url

        self.assertEqual(get_database_url(), test_url)
        self.assertTrue(is_persistent_database_configured())
        self.assertEqual(get_database_backend_type(), "postgres")

        parsed = parse_database_url()
        self.assertTrue(parsed["configured"])
        self.assertEqual(parsed["engine"], "postgres")
        self.assertEqual(parsed["host"], "ep-cool.neon.tech")
        self.assertEqual(parsed["port"], 5432)
        self.assertEqual(parsed["database"], "neondb")
        self.assertEqual(parsed["user"], "user")
        self.assertEqual(parsed["sslmode"], "require")
        # Ensure password is not leaked in sanitized url
        self.assertNotIn("pass@", parsed["sanitized_url"])
        self.assertIn("***@", parsed["sanitized_url"])

    def test_serverless_ephemeral_warning(self):
        """Warns when running on Vercel without persistent database configured."""
        os.environ.pop("DATABASE_URL", None)
        os.environ.pop("POSTGRES_URL", None)
        os.environ["VERCEL"] = "1"

        status = get_persistence_status()
        self.assertTrue(status["is_serverless"])
        self.assertFalse(status["is_persistent"])
        self.assertEqual(status["storage_mode"], "ephemeral_sqlite")
        self.assertIsNotNone(status["warning"])
        self.assertIn("/tmp", status["warning"])

    def test_sqlite_ddl_conversion(self):
        """Converts SQLite AUTOINCREMENT and PRAGMA to PostgreSQL-friendly syntax."""
        sqlite_ddl = """
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
        pg_ddl = convert_sqlite_to_postgres_ddl(sqlite_ddl)
        self.assertNotIn("AUTOINCREMENT", pg_ddl)
        self.assertNotIn("PRAGMA", pg_ddl)
        self.assertIn("SERIAL PRIMARY KEY", pg_ddl)

    def test_row_dict_access(self):
        """RowDict allows both key-based and integer-indexed column access."""
        row = RowDict({"id": 1, "username": "alice", "email": "alice@example.com"})
        self.assertEqual(row["id"], 1)
        self.assertEqual(row["username"], "alice")
        self.assertEqual(row[0], 1)
        self.assertEqual(row[1], "alice")
        self.assertEqual(row.get(2), "alice@example.com")
        self.assertIsNone(row.get(10))

    def test_postgres_cursor_query_conversion(self):
        """PostgresCursorWrapper converts ? placeholders to %s."""
        mock_raw_cursor = MagicMock()
        mock_raw_cursor.description = [("id",), ("name",)]
        mock_raw_cursor.fetchone.return_value = (42, "Bob")
        mock_raw_cursor.fetchall.return_value = [(42, "Bob"), (43, "Charlie")]

        cursor = PostgresCursorWrapper(mock_raw_cursor)
        cursor.execute("SELECT * FROM users WHERE id = ? AND status = ?", (42, "active"))

        # Verify query was transformed
        mock_raw_cursor.execute.assert_called_with(
            "SELECT * FROM users WHERE id = %s AND status = %s", (42, "active")
        )

        row = cursor.fetchone()
        self.assertEqual(row["id"], 42)
        self.assertEqual(row["name"], "Bob")
        self.assertEqual(row[0], 42)

        rows = cursor.fetchall()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["name"], "Charlie")

    def test_connection_fallback_to_sqlite(self):
        """create_connection falls back to SQLite when PostgreSQL drivers are missing or offline."""
        os.environ["DATABASE_URL"] = "postgresql://localhost:5432/nonexistent_db"
        with patch("utils.persistent_db.is_persistent_database_configured", return_value=False):
            conn = db_conn.create_connection(":memory:")
            self.assertIsNotNone(conn)
            cur = conn.cursor()
            cur.execute("CREATE TABLE test (val TEXT)")
            cur.execute("INSERT INTO test VALUES (?)", ("hello",))
            row = cur.execute("SELECT * FROM test").fetchone()
            self.assertEqual(row["val"], "hello")
            conn.close()


if __name__ == "__main__":
    unittest.main()
