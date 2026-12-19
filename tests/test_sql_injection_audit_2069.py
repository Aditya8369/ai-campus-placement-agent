"""Unit and integration tests for SQL Injection Audit & Allowlist Hardening (#2069)."""

import importlib.machinery
import os
import pathlib
import sqlite3
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from unittest.mock import patch

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_optional_stubs() -> None:
    if "dotenv" not in sys.modules:
        mod = types.ModuleType("dotenv")
        mod.__spec__ = importlib.machinery.ModuleSpec("dotenv", loader=None)
        mod.load_dotenv = lambda *a, **kw: False
        sys.modules["dotenv"] = mod

    try:
        import flask  # noqa: F401
    except ImportError:
        flask_mod = types.ModuleType("flask")
        flask_mod.__spec__ = importlib.machinery.ModuleSpec("flask", loader=None)
        for attr in (
            "request",
            "jsonify",
            "flash",
            "redirect",
            "url_for",
            "make_response",
            "render_template",
            "current_app",
            "session",
            "g",
            "Blueprint",
            "abort",
        ):
            setattr(flask_mod, attr, types.SimpleNamespace())
        sys.modules["flask"] = flask_mod

    try:
        import werkzeug.security  # noqa: F401
    except ImportError:
        wz = types.ModuleType("werkzeug")
        wz.__spec__ = importlib.machinery.ModuleSpec("werkzeug", loader=None, is_package=True)
        wz.__path__ = []
        wz_sec = types.ModuleType("werkzeug.security")
        wz_sec.__spec__ = importlib.machinery.ModuleSpec("werkzeug.security", loader=None)
        wz_sec.generate_password_hash = lambda pw, *a, **kw: f"stub:{pw}"
        wz_sec.check_password_hash = lambda h, pw: h == f"stub:{pw}"
        wz.security = wz_sec
        sys.modules["werkzeug"] = wz
        sys.modules["werkzeug.security"] = wz_sec


_ensure_optional_stubs()

import scripts.check_sql_safety as check_sql_safety  # noqa: E402
from utils.api_query_validator import (  # noqa: E402
    QueryValidationError,
    ValidatedListQuery,
    validate_list_query_params,
)
from utils.sql_safety import (  # noqa: E402
    build_alter_add_column_sql,
    build_assignments_sql,
    build_delete_sql,
    build_pragma_table_info_sql,
    build_select_sql,
    build_update_sql,
    build_where_sql,
    placeholder_list,
    require_allowlisted,
    require_valid_identifier,
    resolve_sort_clause,
    validate_identifiers,
)


class TestSqlSafetyLinter(unittest.TestCase):
    """Ensure AST lint rule catches unsafe SQL formatting and passes on the repo."""

    def test_repository_has_zero_unsafe_sql_strings(self):
        violations = check_sql_safety.scan_repository(REPO_ROOT)
        self.assertEqual(
            violations,
            [],
            f"Found unsafe SQL formatting in repository: {violations[:10]}",
        )

    def test_detects_fstring_select(self):
        src = 'def f(q):\n    return f"SELECT * FROM users WHERE name = \'{q}\'"\n'
        hits = check_sql_safety.scan_source_for_unsafe_sql(src, "sample.py")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][2], "sql-fstring")

    def test_detects_format_sql(self):
        src = 'def f(uid):\n    return "SELECT id FROM users WHERE id = {}".format(uid)\n'
        hits = check_sql_safety.scan_source_for_unsafe_sql(src, "sample.py")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][2], "sql-format")

    def test_detects_percent_format_sql(self):
        src = 'def f(uid):\n    return "DELETE FROM users WHERE id = \'%s\'" % uid\n'
        hits = check_sql_safety.scan_source_for_unsafe_sql(src, "sample.py")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][2], "sql-percent-format")

    def test_detects_fstring_pragma(self):
        src = 'def f(tbl):\n    return f"PRAGMA table_info({tbl})"\n'
        hits = check_sql_safety.scan_source_for_unsafe_sql(src, "sample.py")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][2], "sql-fstring")

    def test_allows_parameterized_static_sql(self):
        src = 'def f(conn, q):\n    return conn.execute("SELECT * FROM users WHERE email = ?", (q,))\n'
        hits = check_sql_safety.scan_source_for_unsafe_sql(src, "sample.py")
        self.assertEqual(hits, [])


class TestSqlSafetyHelpers(unittest.TestCase):
    """Validate identifier, allowlist, sort-map, and query-assembly guards."""

    def test_require_valid_identifier(self):
        self.assertEqual(require_valid_identifier("job_applications"), "job_applications")
        for bad in (
            "",
            "users; DROP TABLE users;--",
            "1users",
            "users OR 1=1",
            "col`name",
            "name'",
        ):
            with self.assertRaises(ValueError):
                require_valid_identifier(bad)

    def test_require_allowlisted_blocks_unlisted_table(self):
        allowed = frozenset({"users", "analyses"})
        self.assertEqual(require_allowlisted("users", allowed, kind="table"), "users")
        for bad in ("sqlite_master", "passwords", "users; --"):
            with self.assertRaises(ValueError):
                require_allowlisted(bad, allowed, kind="table")

    def test_validate_identifiers_and_builders(self):
        self.assertEqual(placeholder_list(3), "?, ?, ?")
        with self.assertRaises(ValueError):
            placeholder_list(0)

        cols = validate_identifiers(["id", "email"], allowlist={"id", "email", "role"})
        self.assertEqual(cols, ["id", "email"])
        self.assertEqual(build_assignments_sql(["email", "role"], allowlist={"email", "role"}), "email = ?, role = ?")
        self.assertEqual(build_pragma_table_info_sql("users", allowlist={"users"}), "PRAGMA table_info(users)")
        self.assertEqual(
            build_alter_add_column_sql("users", "is_active", "INTEGER DEFAULT 1", table_allowlist={"users"}),
            "ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1",
        )
        with self.assertRaises(ValueError):
            build_alter_add_column_sql("users", "x", "TEXT; DROP TABLE users;--")

        sql = build_select_sql(
            "users",
            columns=("id", "email"),
            where_sql=build_where_sql(["role = ?"]),
            order_by_sql="ORDER BY created_at DESC",
            limit_sql="LIMIT ? OFFSET ?",
            table_allowlist={"users"},
        )
        self.assertEqual(sql, "SELECT id, email FROM users WHERE role = ? ORDER BY created_at DESC LIMIT ? OFFSET ?")
        self.assertEqual(
            build_update_sql("users", "role = ?", "WHERE id = ?", table_allowlist={"users"}),
            "UPDATE users SET role = ? WHERE id = ?",
        )
        self.assertEqual(
            build_delete_sql("users", "WHERE id = ?", table_allowlist={"users"}),
            "DELETE FROM users WHERE id = ?",
        )

    def test_resolve_sort_clause_rejects_injection_sort_keys(self):
        sort_map = {
            "newest": "created_at DESC",
            "company": "company_name ASC",
        }
        self.assertEqual(resolve_sort_clause("company", sort_map, "newest"), "company_name ASC")
        for malicious in (
            None,
            "",
            "company_name; DROP TABLE job_applications; --",
            "created_at DESC, (SELECT CASE WHEN 1=1 THEN 1 ELSE 2 END)",
            "1=1 OR 1=1",
        ):
            self.assertEqual(resolve_sort_clause(malicious, sort_map, "newest"), "created_at DESC")

    def test_api_query_validator_blocks_injection_params(self):
        with self.assertRaises(QueryValidationError):
            validate_list_query_params(
                {"sort_by": "created_at; DROP TABLE users; --"},
                allowed_sort_fields=("created_at", "title"),
                default_sort_by="created_at",
            )
        with self.assertRaises(QueryValidationError):
            validate_list_query_params(
                {"sort_dir": "asc; DROP TABLE users"},
                allowed_sort_fields=("created_at",),
                default_sort_by="created_at",
            )
        with self.assertRaises(QueryValidationError):
            validate_list_query_params(
                {"status": "applied' OR '1'='1"},
                allowed_sort_fields=("created_at",),
                default_sort_by="created_at",
                allowed_filters=("status",),
            )
        q = ValidatedListQuery(page=1, per_page=20, offset=0, sort_by="bad_col", sort_dir="asc")
        with self.assertRaises(ValueError):
            q.build_order_by_sql({"created_at": "created_at"})
        q2 = ValidatedListQuery(page=1, per_page=20, offset=0, sort_by="inject", sort_dir="desc")
        with self.assertRaises(ValueError):
            q2.build_order_by_sql({"inject": "created_at; DROP TABLE users"})


def _create_test_schema(db_path: str) -> None:
    import utils.database as udb

    udb.init_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executemany(
        "INSERT INTO users (id, name, email, password_hash) VALUES (?, ?, ?, ?)",
        [
            ("u1", "Asha Sharma", "asha@example.edu", "hash1"),
            ("u2", "Rohan Verma", "rohan@demo.aicampus.local", "hash2"),
            ("admin1", "Placement Lead", "admin@example.edu", "hash3"),
        ],
    )
    conn.executemany(
        """
        INSERT INTO job_applications (
            id, student_id, company_name, role_title, status, application_date
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            ("app1", "u1", "Acme Systems", "SDE-1", "applied", "2026-02-01"),
            ("app2", "u1", "Beta Cloud", "Backend Engineer", "interviewing", "2026-02-10"),
            ("app3", "u2", "Secret Corp", "ML Engineer", "offer", "2026-02-15"),
        ],
    )
    conn.executemany(
        """
        INSERT INTO interview_experiences (
            id, student_id, candidate_name, company_name, role_title, interview_date,
            rounds_json, overall_verdict, difficulty_level, tips_and_preparation,
            helpful_count, reported_flag
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("exp1", "u1", "Asha", "Acme Systems", "SDE-1", "2026-02-01", "[]", "Selected", "Medium", "Asked binary search and arrays", 15, 0),
            ("exp2", "u2", "Rohan", "Beta Cloud", "Backend Engineer", "2026-02-10", "[]", "Pending", "Hard", "System design round on queues", 4, 0),
        ],
    )
    conn.executemany(
        """
        INSERT INTO analyses (
            id, student_id, resume_filename, company_name, target_role, results_json
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            ("an1", "u1", "asha_resume.pdf", "Acme Systems", "SDE-1", '{"ats_score": 82, "match_percentage": 88}'),
            ("an2", "u1", "asha_resume_v2.pdf", "Beta Cloud", "Backend Engineer", '{"ats_score": 74, "match_percentage": 79}'),
            ("an3", "u2", "rohan.pdf", "Secret Corp", "ML Engineer", '{"ats_score": 91, "match_percentage": 95}'),
        ],
    )
    conn.commit()
    conn.close()


class TestSearchAndSortInjectionResistance(unittest.TestCase):
    """Test real search, filter, and sort functions against SQLi payloads."""

    INJECTION_PAYLOADS = [
        "' OR '1'='1",
        "\" OR \"1\"=\"1",
        "'; DROP TABLE users; --",
        "Acme%' OR '1'='1' --",
        "UNION SELECT password_hash FROM users --",
        "company_name DESC; DELETE FROM job_applications; --",
    ]

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "sqli_test.sqlite3")
        _create_test_schema(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    @contextmanager
    def _open_conn(self, *args, **kwargs):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _assert_integrity(self):
        with self._open_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0], 3)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM job_applications").fetchone()[0], 3)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM interview_experiences").fetchone()[0], 2)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0], 3)

    def test_tracker_get_job_applications_resists_sqli(self):
        import db.tracker as db_tracker

        with patch("db.tracker.get_connection", side_effect=self._open_conn):
            normal = db_tracker.get_job_applications("u1", search_query="Acme")
            self.assertEqual(len(normal), 1)
            self.assertEqual(normal[0]["company_name"], "Acme Systems")

            for payload in self.INJECTION_PAYLOADS:
                res = db_tracker.get_job_applications("u1", search_query=payload, sort_by=payload)
                self.assertEqual(res, [], f"Search injection returned unexpected rows for {payload!r}")

                sorted_res = db_tracker.get_job_applications("u1", sort_by=payload)
                self.assertEqual({r["student_id"] for r in sorted_res}, {"u1"})
                self.assertEqual(len(sorted_res), 2)

        self._assert_integrity()

    def test_database_get_job_applications_resists_sqli(self):
        import utils.database as udb

        for payload in self.INJECTION_PAYLOADS:
            res = udb.get_job_applications("u1", search_query=payload, sort_by=payload, db_path=self.db_path)
            self.assertEqual(res, [])
            sorted_res = udb.get_job_applications("u1", sort_by=payload, db_path=self.db_path)
            self.assertEqual({r["id"] for r in sorted_res}, {"app1", "app2"})

        self._assert_integrity()

    def test_interviews_and_experience_search_resist_sqli(self):
        import db.interviews as db_interviews
        from utils.experience_search_service import search_and_filter_interview_experiences

        with patch("db.interviews.get_connection", side_effect=self._open_conn):
            baseline = db_interviews.get_interview_experiences(search_query="Acme")
            self.assertEqual(len(baseline), 1)

            for payload in self.INJECTION_PAYLOADS:
                res = db_interviews.get_interview_experiences(search_query=payload, sort_by=payload)
                self.assertEqual(res, [])
                filtered = db_interviews.get_interview_experiences(company_name=payload, sort_by=payload)
                self.assertEqual(filtered, [])
                sorted_all = db_interviews.get_interview_experiences(sort_by=payload)
                self.assertEqual(len(sorted_all), 2)

        with patch("utils.experience_search_service.get_db_connection", side_effect=self._open_conn):
            for payload in self.INJECTION_PAYLOADS:
                data = search_and_filter_interview_experiences(search_query=payload, sort_by=payload)
                self.assertEqual(data["experiences"], [])
                sorted_page = search_and_filter_interview_experiences(sort_by=payload)
                self.assertEqual(sorted_page["total_matches"], 2)

        self._assert_integrity()

    def test_placement_history_sort_resists_sqli(self):
        import utils.database as udb

        for payload in self.INJECTION_PAYLOADS:
            result = udb.get_user_placement_history("u1", sort_by=payload, db_path=self.db_path)
            self.assertIsInstance(result, dict)
            rows = result.get("analyses", result.get("history", []))
            self.assertIsInstance(rows, list)

        self._assert_integrity()

    def test_admin_user_search_resists_sqli(self):
        import utils.admin_user_service as admin_svc

        with self._open_conn() as conn:
            baseline = admin_svc.list_users_for_admin(search_query="Asha", conn=conn)
            self.assertEqual(baseline["total_count"], 1)

            for payload in self.INJECTION_PAYLOADS:
                res = admin_svc.list_users_for_admin(search_query=payload, status_filter=payload, conn=conn)
                self.assertEqual(res["users"], [])

        self._assert_integrity()

    def test_company_profile_search_resists_sqli(self):
        import utils.company_profile_manager as cpm

        with patch("utils.company_profile_manager.get_db_connection", side_effect=self._open_conn):
            with self._open_conn() as conn:
                cpm.ensure_company_profiles_table(conn)
                conn.commit()
            cpm.create_company_profile("Acme Corp", industry="Technology")
            baseline = cpm.list_company_profiles(search_query="Acme")
            self.assertEqual(len(baseline), 1)
            for payload in self.INJECTION_PAYLOADS:
                rows = cpm.list_company_profiles(search_query=payload)
                self.assertEqual(rows, [])

        self._assert_integrity()

    def test_seed_data_count_and_reset_are_parameterized(self):
        import utils.seed_data as seed_data

        domain = getattr(seed_data, "SEED_EMAIL_DOMAIN", "demo.aicampus.local").lstrip("@")
        with self._open_conn() as conn:
            conn.execute(
                "UPDATE users SET email = ? WHERE id = ?",
                (f"rohan@{domain}", "u2"),
            )
            conn.commit()

        status_before = seed_data.get_seed_status(db_path=self.db_path)
        self.assertEqual(status_before["counts"]["users"]["seed"], 1)
        removed = seed_data.reset_seed_data(db_path=self.db_path)
        self.assertEqual(removed["details"]["users"], 1)
        with self._open_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0], 2)

    def test_student_data_exporter_blocks_unlisted_tables(self):
        from utils import student_data_exporter

        with self._open_conn() as conn:
            cur = conn.cursor()
            with patch("utils.student_data_exporter._table_exists", return_value=True):
                with self.assertRaises(ValueError):
                    student_data_exporter._table_columns(cur, "sqlite_master; DROP TABLE users")
            with self.assertRaises(ValueError):
                build_pragma_table_info_sql("secret_table", allowlist=student_data_exporter._EXPORT_TABLE_ALLOWLIST)


if __name__ == "__main__":
    unittest.main()
