"""
Tests for SQLite WAL mode, busy_timeout enforcement, concurrent analysis + interview writes,
and README documentation (#1492).
"""

import importlib.util
import os
import sqlite3
import sys
import tempfile
import threading
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *a, **kw: None
    sys.modules["dotenv"] = dotenv_stub

if "flask" not in sys.modules and importlib.util.find_spec("flask") is None:
    flask_stub = types.ModuleType("flask")
    flask_stub.has_request_context = lambda: False
    flask_stub.session = {}
    flask_stub.g = types.SimpleNamespace()
    flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    flask_stub.jsonify = lambda *a, **kw: (a[0] if a else kw)
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda loc, *a, **kw: loc
    flask_stub.url_for = lambda ep, *a, **kw: f"/{ep}"
    flask_stub.make_response = lambda body="", *a, **kw: body
    flask_stub.render_template = lambda tpl, *a, **kw: tpl
    flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = flask_stub

import config  # noqa: E402
from db import connection as db_conn  # noqa: E402
from utils import database as db_facade  # noqa: E402


class TestSQLiteWALConcurrency1492(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "concurrent_test.db"
        self.saved_db_path = config.DATABASE_PATH
        self.saved_db_url = config.DATABASE_URL
        config.DATABASE_PATH = self.db_path
        config.DATABASE_URL = ""
        self._saved_env = {}
        for key in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL"):
            if key in os.environ:
                self._saved_env[key] = os.environ.pop(key)
        db_facade.init_db()

    def tearDown(self):
        config.DATABASE_PATH = self.saved_db_path
        config.DATABASE_URL = self.saved_db_url
        for key, val in self._saved_env.items():
            os.environ[key] = val
        self.tmp_dir.cleanup()

    def test_wal_and_busy_timeout_set_on_all_connection_factories(self):
        for label, opener in (
            ("utils.database.get_db_connection", lambda: db_facade.get_db_connection()),
            ("db.connection.create_connection", lambda: db_conn.create_connection(str(self.db_path))),
            (
                "db.connection.connect_service_db",
                lambda: db_conn.connect_service_db(str(self.db_path), default_path="other.db"),
            ),
        ):
            with self.subTest(factory=label):
                conn = opener()
                try:
                    mode = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
                    busy_timeout = int(conn.execute("PRAGMA busy_timeout").fetchone()[0])
                    foreign_keys = int(conn.execute("PRAGMA foreign_keys").fetchone()[0])
                    self.assertEqual(mode, "wal")
                    self.assertGreaterEqual(busy_timeout, 5000)
                    self.assertEqual(busy_timeout, config.SQLITE_BUSY_TIMEOUT_MS)
                    self.assertEqual(foreign_keys, 1)
                finally:
                    conn.close()

    def test_concurrent_analysis_and_interview_writes_without_operational_error(self):
        # Seed initial interview sessions alongside concurrent new analyses + interview saves
        total_workers = 10
        for i in range(total_workers):
            if i % 2 == 1:
                aid = f"seed-ana-{i}"
                db_facade.save_analysis(
                    analysis_id=aid,
                    resume_filename="resume.pdf",
                    company_name="Acme",
                    job_description="Backend SWE",
                    results_dict={"resume_analysis": {"ats_score": 80}},
                    student_id=f"student-{i}",
                )
                db_facade.create_interview_session(
                    interview_id=f"sess-{i}",
                    analysis_id=aid,
                    questions_list=[{"index": 0, "type": "Technical", "question": "Explain GIL."}],
                )

        barrier = threading.Barrier(total_workers)

        def worker(idx: int):
            barrier.wait(timeout=10)
            if idx % 2 == 0:
                for step in range(3):
                    aid = f"conc-ana-{idx}-{step}"
                    db_facade.save_analysis(
                        analysis_id=aid,
                        resume_filename=f"resume_{idx}_{step}.pdf",
                        company_name=f"Company_{idx}",
                        job_description="Full Stack Engineer",
                        results_dict={"resume_analysis": {"ats_score": 75 + step}},
                        student_id=f"conc-student-{idx}",
                    )
                    rec = db_facade.get_analysis(aid)
                    self.assertIsNotNone(rec)
            else:
                sid = f"sess-{idx}"
                for step in range(3):
                    answers = [{"question_index": 0, "answer": f"Answer iteration {step}"}]
                    db_facade.update_interview_session(
                        interview_id=sid,
                        current_question_index=1,
                        answers_list=answers,
                        completed=(step == 2),
                    )
                    sess = db_facade.get_interview_session(sid)
                    self.assertIsNotNone(sess)
            return True

        with ThreadPoolExecutor(max_workers=total_workers) as pool:
            futures = [pool.submit(worker, i) for i in range(total_workers)]
            results = [f.result(timeout=30) for f in futures]

        self.assertEqual(results, [True] * total_workers)

        # Verify all concurrent writes persisted intact
        for idx in range(total_workers):
            if idx % 2 == 0:
                for step in range(3):
                    rec = db_facade.get_analysis(f"conc-ana-{idx}-{step}")
                    self.assertIsNotNone(rec)
                    self.assertEqual(rec["results"]["resume_analysis"]["ats_score"], 75 + step)
            else:
                sess = db_facade.get_interview_session(f"sess-{idx}")
                self.assertIsNotNone(sess)
                self.assertEqual(sess["completed"], 1)
                self.assertEqual(sess["answers"][0]["answer"], "Answer iteration 2")

    def test_readme_documents_wal_mode_and_busy_timeout(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("journal_mode=WAL", readme)
        self.assertIn("busy_timeout", readme)
        self.assertIn("SQLITE_BUSY_TIMEOUT_MS", readme)


if __name__ == "__main__":
    unittest.main()
