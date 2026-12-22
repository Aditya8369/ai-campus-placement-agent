"""
Tests for Reusable Test Data Factories & Production Guard (#2447).
"""

import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

import config
from tests.factories import (
    ProductionDataGuardError,
    assert_non_production_target,
    build_analysis,
    build_application,
    build_resume,
    build_student,
    create_analysis,
    create_application,
    create_resume,
    create_student,
    make_analysis,
    make_application,
    make_resume,
    make_student,
)


class TestFactoriesContractAndOverrides(unittest.TestCase):
    def test_builders_create_valid_records_with_overridable_fields(self):
        s1 = make_student()
        s2 = build_student(
            student_id="stu-custom-42",
            name="Asha Kulkarni",
            email="asha@example.test",
            cgpa=9.2,
            skills=["Python", "Go"],
        )
        self.assertNotEqual(s1["id"], s2["id"])
        self.assertEqual(s2["id"], "stu-custom-42")
        self.assertEqual(s2["full_name"], "Asha Kulkarni")
        self.assertEqual(s2["cgpa"], 9.2)
        self.assertEqual(s2["skills"], ["Python", "Go"])
        self.assertTrue(s1["email"].endswith("@example.test"))

        r1 = make_resume(s2["id"])
        r2 = build_resume(
            s2["id"],
            version_label="v2 - SRE",
            target_company="Stripe",
            ats_score=91.5,
        )
        self.assertEqual(r1["student_id"], s2["id"])
        self.assertGreater(len(r1["resume_text"]), 100)
        self.assertEqual(r2["version_label"], "v2 - SRE")
        self.assertEqual(r2["target_company"], "Stripe")
        self.assertEqual(r2["ats_score"], 91.5)

        a1 = make_analysis(s2["id"], company_name="Cloudflare", ats_score=89, missing_skills=["Kafka"])
        a2 = build_analysis(results={"resume_analysis": {"ats_score": 70}})
        self.assertEqual(a1["student_id"], s2["id"])
        self.assertEqual(a1["company_name"], "Cloudflare")
        self.assertEqual(a1["results"]["resume_analysis"]["ats_score"], 89)
        self.assertEqual(a1["results"]["job_match"]["missing_skills"], ["Kafka"])
        self.assertEqual(a2["results"]["resume_analysis"]["ats_score"], 70)

        app1 = make_application(
            s2["id"],
            company_name="Razorpay",
            role_title="Backend Engineer",
            status="Interview",
            deadline_date="2027-02-01",
        )
        app2 = build_application(company="Zoho", role="MTS", status="applied")
        self.assertEqual(app1["company_name"], "Razorpay")
        self.assertEqual(app1["role_title"], "Backend Engineer")
        self.assertEqual(app1["status"], "Interview")
        self.assertEqual(app2["company"], "Zoho")

    def test_persisting_factories_work_on_isolated_databases(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "factory_unit_test.db"
            conn = sqlite3.connect(":memory:")
            conn.execute("CREATE TABLE users (id TEXT PRIMARY KEY, name TEXT, email TEXT, password_hash TEXT)")
            conn.execute("CREATE TABLE analyses (id TEXT PRIMARY KEY, company_name TEXT, resume_text TEXT, job_description TEXT, results_json TEXT, student_id TEXT)")
            conn.execute("CREATE TABLE job_applications (id TEXT PRIMARY KEY, student_id TEXT, company_name TEXT, role_title TEXT, status TEXT, application_date TEXT, job_url TEXT, notes TEXT, deadline_date TEXT)")

            stu = create_student(conn=conn, name="In-Memory Student")
            ana = create_analysis(stu["id"], conn=conn, company_name="InMemoryCorp", ats_score=87)
            app = create_application(stu["id"], conn=conn, company_name="InMemoryCorp", role_title="SWE")

            self.assertEqual(conn.execute("SELECT name FROM users WHERE id = ?", (stu["id"],)).fetchone()[0], "In-Memory Student")
            self.assertEqual(conn.execute("SELECT company_name FROM analyses WHERE id = ?", (ana["id"],)).fetchone()[0], "InMemoryCorp")
            self.assertEqual(conn.execute("SELECT role_title FROM job_applications WHERE id = ?", (app["id"],)).fetchone()[0], "SWE")
            conn.close()

            # File-based isolated resume persistence
            res = create_resume(stu["id"], db_path=str(db_path), version_label="v1 - Cloud", target_company="Vercel")
            self.assertEqual(res["version_label"], "v1 - Cloud")

    def test_factories_refuse_to_touch_production_or_default_database(self):
        fake_prod_db = Path("/var/lib/ai_campus/placement_agent.db")
        with mock.patch.object(config, "DATABASE_PATH", str(fake_prod_db)):
            with self.assertRaises(ProductionDataGuardError):
                assert_non_production_target()

        with self.assertRaises(ProductionDataGuardError):
            create_analysis(db_path="/var/lib/app/placement_agent.db")

        with mock.patch.dict(
            os.environ,
            {"DATABASE_URL": "postgresql://prod_user:pw@db.prod.example.com:5432/prod_db"},
            clear=False,
        ):
            with self.assertRaises(ProductionDataGuardError):
                assert_non_production_target()


class TestExistingTestsMigratedToFactories(unittest.TestCase):
    def test_contributing_guide_documents_factory_examples(self):
        repo_root = Path(__file__).resolve().parents[1]
        doc = (repo_root / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("tests/factories.py", doc)
        self.assertIn("make_student", doc)
        self.assertIn("create_analysis", doc)
        self.assertIn("create_application", doc)


if __name__ == "__main__":
    unittest.main()
