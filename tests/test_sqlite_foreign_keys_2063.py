"""
Tests for Issue #2063: Enforce SQLite PRAGMA foreign_keys=ON and ON DELETE CASCADE.
"""

from __future__ import annotations

import glob
import importlib.machinery
import importlib.util
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import types

# Minimal stubs ONLY when running under stripped system Python without Flask/python-dotenv
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

if "flask" not in sys.modules and importlib.util.find_spec("flask") is None:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.__spec__ = importlib.machinery.ModuleSpec("flask", None)
    _flask_stub.has_request_context = lambda: False
    _flask_stub.has_app_context = lambda: False
    _flask_stub.session = {}
    _flask_stub.g = types.SimpleNamespace()
    _flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    _flask_stub.jsonify = lambda *a, **kw: (a[0] if a else kw)
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda loc, *a, **kw: loc
    _flask_stub.url_for = lambda ep, *a, **kw: f"/{ep}"
    _flask_stub.make_response = lambda body="", *a, **kw: body
    _flask_stub.render_template = lambda tpl, *a, **kw: tpl
    _flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = _flask_stub

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config  # noqa: E402
from db.analyses import delete_analysis, save_analysis  # noqa: E402
from db.connection import (  # noqa: E402
    connect_service_db,
    create_connection,
    enable_sqlite_foreign_keys,
    get_connection,
    get_db_connection,
)
from db.interviews import create_interview_session, ensure_interview_answers_table  # noqa: E402
from db.migrations import MIGRATIONS, run_migrations  # noqa: E402
from db.tracker import delete_job_application, save_job_application  # noqa: E402
from utils.analysis_feedback_service import init_feedback_reports_table  # noqa: E402
from utils.application_reflections_service import ensure_reflections_tables  # noqa: E402
from utils.application_timeline_service import (  # noqa: E402
    ensure_application_timeline_table,
    log_application_activity,
)
from utils.drive_day_checklist import (  # noqa: E402
    get_drive_day_checklist,
    init_drive_day_checklist_table,
)
from utils.interview_session_service import ensure_interview_session_pause_table  # noqa: E402
from utils.referral_contacts_service import ensure_referral_contacts_table  # noqa: E402
from utils.sqlite_write_guard import SafeSQLiteWriter  # noqa: E402


class TestPerConnectionForeignKeyPragma(unittest.TestCase):
    def test_every_sqlite_connect_call_sets_pragma_foreign_keys(self) -> None:
        missing: list[str] = []
        roots = [
            REPO_ROOT / "app.py",
            REPO_ROOT / "db",
            REPO_ROOT / "routes",
            REPO_ROOT / "utils",
            REPO_ROOT / "scripts",
        ]
        py_files: list[Path] = []
        for entry in roots:
            if entry.is_file():
                py_files.append(entry)
            elif entry.exists():
                py_files.extend(sorted(entry.rglob("*.py")))

        for py_file in py_files:
            rel = py_file.relative_to(REPO_ROOT).as_posix()
            lines = py_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(lines):
                if "sqlite3.connect(" in line or "_sqlite3.connect(" in line:
                    window = "\n".join(lines[idx : min(len(lines), idx + 6)])
                    if (
                        "PRAGMA foreign_keys" not in window
                        and "configure_sqlite_connection" not in window
                        and "enable_sqlite_foreign_keys" not in window
                    ):
                        missing.append(f"{rel}:{idx + 1}: {line.strip()}")

        self.assertEqual(
            missing,
            [],
            f"sqlite3.connect calls missing PRAGMA foreign_keys=ON:\n" + "\n".join(missing),
        )

    def test_connection_helpers_enable_foreign_keys(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db_file = str(Path(td) / "fk_conn.db")
            for opener in (
                lambda: create_connection(db_file),
                lambda: get_db_connection(db_file),
                lambda: connect_service_db(db_file, default_path="unused.db"),
            ):
                conn = opener()
                try:
                    self.assertEqual(
                        int(conn.execute("PRAGMA foreign_keys").fetchone()[0]),
                        1,
                    )
                finally:
                    conn.close()

            writer_conn = SafeSQLiteWriter(db_file)._connect()
            try:
                self.assertEqual(
                    int(writer_conn.execute("PRAGMA foreign_keys").fetchone()[0]),
                    1,
                )
            finally:
                writer_conn.close()

            raw_conn = sqlite3.connect(":memory:")
            try:
                self.assertEqual(int(raw_conn.execute("PRAGMA foreign_keys").fetchone()[0]), 0)
                enable_sqlite_foreign_keys(raw_conn)
                self.assertEqual(int(raw_conn.execute("PRAGMA foreign_keys").fetchone()[0]), 1)
            finally:
                raw_conn.close()


class TestCascadeSchemaAndParentDeletion(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "fk_cascade_test.db"
        self._db_patch = mock.patch.object(config, "DATABASE_PATH", str(self.db_path))
        self._cfg_patch = mock.patch.object(config.Config, "DATABASE_PATH", str(self.db_path))
        self._db_patch.start()
        self._cfg_patch.start()

        run_migrations(str(self.db_path))
        with get_connection() as conn:
            ensure_interview_answers_table(conn)
            ensure_interview_session_pause_table(conn)
            ensure_application_timeline_table(conn)
            ensure_referral_contacts_table(conn)
            init_drive_day_checklist_table(conn)
        init_feedback_reports_table()
        ensure_reflections_tables()

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_child_tables_configure_on_delete_cascade_or_set_null(self) -> None:
        expected_policies = [
            ("interviews", "analysis_id", "analyses", "CASCADE"),
            ("interview_answers", "session_id", "interviews", "CASCADE"),
            ("interview_session_state", "analysis_id", "analyses", "CASCADE"),
            ("ai_analysis_feedback_reports", "analysis_id", "analyses", "CASCADE"),
            ("application_rounds", "application_id", "job_applications", "CASCADE"),
            ("application_round_reflections", "application_id", "job_applications", "CASCADE"),
            ("application_round_reflections", "round_id", "application_rounds", "CASCADE"),
            ("job_application_activity_timeline", "application_id", "job_applications", "CASCADE"),
            ("job_application_contacts", "application_id", "job_applications", "CASCADE"),
            ("analysis_cache", "analysis_id", "analyses", "CASCADE"),
            ("shared_reports", "analysis_id", "analyses", "CASCADE"),
            ("shared_report_views", "share_id", "shared_reports", "CASCADE"),
            ("secure_shared_reports", "analysis_id", "analyses", "CASCADE"),
            ("peer_group_members", "group_id", "peer_accountability_groups", "CASCADE"),
            ("peer_group_goals", "group_id", "peer_accountability_groups", "CASCADE"),
            ("peer_group_member_progress", "goal_id", "peer_group_goals", "CASCADE"),
            ("announcement_dismissals", "announcement_id", "announcements", "CASCADE"),
            ("referral_contacts", "application_id", "job_applications", "SET NULL"),
        ]

        with get_connection() as conn:
            for table, col, ref_table, expected_action in expected_policies:
                fks = conn.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
                matched = [
                    r for r in fks if r[3] == col and r[2] == ref_table
                ]
                self.assertTrue(
                    matched,
                    f"Missing FK on {table}.{col} -> {ref_table}",
                )
                self.assertEqual(
                    str(matched[0][6]).upper(),
                    expected_action,
                    f"{table}.{col} -> {ref_table} has ON DELETE {matched[0][6]}, expected {expected_action}",
                )

    def test_deleting_analysis_cascades_interviews_answers_notes_and_state(self) -> None:
        analysis_id = "ana_fk_2063"
        session_id = "int_fk_2063"
        save_analysis(
            analysis_id=analysis_id,
            resume_filename="resume.pdf",
            company_name="Acme",
            job_description="Backend SWE",
            results_dict={"resume_analysis": {"ats_score": 85}},
            student_id="stu_fk_1",
        )
        create_interview_session(
            session_id,
            analysis_id,
            [{"index": 0, "type": "Technical", "question": "What is WAL?", "is_behavioral": False}],
        )

        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO interview_answers (session_id, analysis_id, question_index, answer_text, score)
                VALUES (?, ?, 0, 'Write-ahead log', 9.0)
                """,
                (session_id, analysis_id),
            )
            conn.execute(
                """
                INSERT INTO interview_session_state (session_id, student_id, analysis_id, status)
                VALUES (?, 'stu_fk_1', ?, 'Paused')
                """,
                (session_id, analysis_id),
            )
            conn.execute(
                """
                INSERT INTO ai_analysis_feedback_reports (report_id, analysis_id, student_id, category, claim_detail)
                VALUES ('rep_1', ?, 'stu_fk_1', 'missing_skill', 'Verify Docker skill')
                """,
                (analysis_id,),
            )
            conn.execute(
                """
                INSERT INTO analysis_annotations (id, analysis_id, student_id, annotation_type, section, content)
                VALUES ('note_1', ?, 'stu_fk_1', 'note', 'General', 'Revisit system design bullets')
                """,
                (analysis_id,),
            )
            conn.commit()

        # Delete via raw SQL with FK enforcement on -> SQLite cascades FK children
        with get_connection() as conn:
            conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
            conn.commit()

            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM interviews WHERE analysis_id = ?", (analysis_id,)).fetchone()[0],
                0,
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM interview_answers WHERE session_id = ?", (session_id,)).fetchone()[0],
                0,
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM interview_session_state WHERE analysis_id = ?", (analysis_id,)).fetchone()[0],
                0,
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM ai_analysis_feedback_reports WHERE analysis_id = ?", (analysis_id,)).fetchone()[0],
                0,
            )
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

        # Also test delete_analysis() application helper cleaning documented alternative tables
        analysis_id_2 = "ana_fk_2063_b"
        save_analysis(
            analysis_id=analysis_id_2,
            resume_filename="resume2.pdf",
            company_name="Beta",
            job_description="SRE",
            results_dict={"resume_analysis": {"ats_score": 80}},
            student_id="stu_fk_1",
        )
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO analysis_annotations (id, analysis_id, student_id, annotation_type, section, content)
                VALUES ('note_2', ?, 'stu_fk_1', 'note', 'General', 'Clean note')
                """,
                (analysis_id_2,),
            )
            conn.execute(
                """
                INSERT INTO analysis_section_feedback (analysis_id, user_id, section, rating, comment)
                VALUES (?, 'stu_fk_1', 'roadmap', 'up', 'Helpful')
                """,
                (analysis_id_2,),
            )
            conn.commit()

        self.assertTrue(delete_analysis(analysis_id_2))
        with get_connection() as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM analysis_annotations WHERE analysis_id = ?", (analysis_id_2,)).fetchone()[0],
                0,
            )
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM analysis_section_feedback WHERE analysis_id = ?", (analysis_id_2,)).fetchone()[0],
                0,
            )
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_deleting_application_cascades_children_and_clears_referral_link(self) -> None:
        student_id = "stu_app_fk_1"
        app_id = "app_fk_1"
        save_job_application(
            app_id=app_id,
            student_id=student_id,
            company_name="Stripe",
            role_title="Backend Engineer",
            status="Interview",
        )
        log_application_activity(app_id, student_id, "Interview", previous_status="Applied", notes="Round scheduled")
        get_drive_day_checklist(student_id, None)  # standalone checklist (must survive)
        get_drive_day_checklist(student_id, app_id)  # app-linked checklist (must be cleaned up)

        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO job_application_contacts (id, application_id, student_id, name, role, email)
                VALUES ('c_1', ?, ?, 'Recruiter R', 'HR', 'r@stripe.com')
                """,
                (app_id, student_id),
            )
            conn.execute(
                """
                INSERT INTO application_rounds (id, application_id, student_id, round_name, round_number, status)
                VALUES ('rnd_1', ?, ?, 'Technical 1', 1, 'completed')
                """,
                (app_id, student_id),
            )
            conn.execute(
                """
                INSERT INTO application_round_reflections (id, student_id, application_id, round_id, round_name)
                VALUES ('ref_1', ?, ?, 'rnd_1', 'Technical 1')
                """,
                (student_id, app_id),
            )
            conn.execute(
                """
                INSERT INTO referral_contacts (id, student_id, name, company, application_id)
                VALUES ('refc_1', ?, 'Alum A', 'Stripe', ?)
                """,
                (student_id, app_id),
            )
            conn.commit()

        self.assertTrue(delete_job_application(app_id, student_id))

        with get_connection() as conn:
            for tbl in (
                "job_application_contacts",
                "application_rounds",
                "application_round_reflections",
                "job_application_activity_timeline",
            ):
                count = conn.execute(f"SELECT COUNT(*) FROM {tbl} WHERE application_id = ?", (app_id,)).fetchone()[0]
                self.assertEqual(count, 0, f"Orphaned rows remain in {tbl}")

            # App-scoped checklist removed, standalone checklist preserved
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM drive_day_checklists WHERE student_id = ? AND application_id = ?",
                    (student_id, app_id),
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM drive_day_checklists WHERE student_id = ? AND application_id = ''",
                    (student_id,),
                ).fetchone()[0],
                1,
            )

            # Referral contact preserved with application_id set to NULL
            ref_row = conn.execute(
                "SELECT application_id FROM referral_contacts WHERE id = 'refc_1'"
            ).fetchone()
            self.assertIsNotNone(ref_row)
            self.assertIsNone(ref_row[0])
            self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_migration_023_upgrades_legacy_no_action_tables_and_prunes_orphans(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            legacy_db = Path(td) / "legacy_no_action.db"
            conn = sqlite3.connect(str(legacy_db))
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(
                """
                CREATE TABLE schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, description TEXT);
                CREATE TABLE schema_version (version TEXT PRIMARY KEY, version_num INTEGER, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, description TEXT);
                CREATE TABLE analyses (
                    id TEXT PRIMARY KEY,
                    resume_filename TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    job_description TEXT,
                    results_json TEXT NOT NULL,
                    student_id TEXT DEFAULT 'default_student',
                    version_number INTEGER DEFAULT 1,
                    target_role TEXT DEFAULT 'Software Engineer',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE interviews (
                    id TEXT PRIMARY KEY,
                    analysis_id TEXT NOT NULL,
                    current_question_index INTEGER NOT NULL DEFAULT 0,
                    questions_json TEXT NOT NULL,
                    answers_json TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (analysis_id) REFERENCES analyses (id)
                );
                CREATE TABLE interview_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    analysis_id TEXT NOT NULL DEFAULT '',
                    question_index INTEGER NOT NULL,
                    question_text TEXT NOT NULL DEFAULT '',
                    question_type TEXT NOT NULL DEFAULT 'Technical',
                    answer_text TEXT NOT NULL DEFAULT '',
                    score REAL NOT NULL DEFAULT 0.0,
                    technical_accuracy REAL,
                    communication_score REAL,
                    confidence_score REAL,
                    verbal_clarity_score REAL,
                    evaluation_json TEXT NOT NULL DEFAULT '{}',
                    attempt_number INTEGER NOT NULL DEFAULT 1,
                    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(session_id, question_index)
                );
                INSERT INTO analyses (id, resume_filename, company_name, results_json)
                VALUES ('a_keep', 'cv.pdf', 'Acme', '{}');
                INSERT INTO interviews (id, analysis_id, questions_json, answers_json)
                VALUES ('i_keep', 'a_keep', '[]', '[]');
                INSERT INTO interview_answers (session_id, analysis_id, question_index, answer_text)
                VALUES ('i_keep', 'a_keep', 0, 'Valid answer');
                INSERT INTO interview_answers (session_id, analysis_id, question_index, answer_text)
                VALUES ('i_orphan', 'a_missing', 0, 'Orphaned answer');
                """
            )
            # Mark prior migrations (001..022) applied so only 023+ executes
            for mig in MIGRATIONS:
                if not mig.version.startswith("023_"):
                    conn.execute(
                        "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
                        (mig.version, mig.description),
                    )
            conn.commit()
            conn.close()

            applied = run_migrations(str(legacy_db))
            self.assertGreaterEqual(applied, 1)

            check_conn = get_db_connection(str(legacy_db))
            try:
                int_fks = check_conn.execute("PRAGMA foreign_key_list('interviews')").fetchall()
                self.assertEqual(str(int_fks[0][6]).upper(), "CASCADE")
                ans_fks = check_conn.execute("PRAGMA foreign_key_list('interview_answers')").fetchall()
                self.assertEqual(str(ans_fks[0][6]).upper(), "CASCADE")

                # Orphan row pruned, valid row retained
                ans_rows = check_conn.execute("SELECT session_id FROM interview_answers").fetchall()
                self.assertEqual([r[0] for r in ans_rows], ["i_keep"])
                self.assertEqual(check_conn.execute("PRAGMA foreign_key_check").fetchall(), [])

                # Deleting parent now cascades through interviews -> interview_answers
                check_conn.execute("DELETE FROM analyses WHERE id = 'a_keep'")
                check_conn.commit()
                self.assertEqual(check_conn.execute("SELECT COUNT(*) FROM interviews").fetchone()[0], 0)
                self.assertEqual(check_conn.execute("SELECT COUNT(*) FROM interview_answers").fetchone()[0], 0)
            finally:
                check_conn.close()


class TestAuditDocAndWorkspaceDatabases(unittest.TestCase):
    def test_existing_workspace_databases_pass_foreign_key_check_and_are_documented(self) -> None:
        audit_doc = (REPO_ROOT / "docs" / "sqlite-foreign-keys-audit.md").read_text(encoding="utf-8")
        self.assertIn("PRAGMA foreign_key_check", audit_doc)
        self.assertIn("ON DELETE CASCADE", audit_doc)
        self.assertIn("placement_agent.db", audit_doc)

        db_patterns = [
            str(REPO_ROOT / "*.db"),
            str(REPO_ROOT / "instance" / "*.db"),
            str(REPO_ROOT / "data" / "*.db"),
            str(REPO_ROOT / "backups" / "*.db"),
        ]
        found_paths = sorted(p for pat in db_patterns for p in glob.glob(pat))
        for path in found_paths:
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                conn.execute("PRAGMA foreign_keys = ON")
                violations = conn.execute("PRAGMA foreign_key_check").fetchall()
                self.assertEqual(violations, [], f"FK violations in {path}: {violations}")
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
