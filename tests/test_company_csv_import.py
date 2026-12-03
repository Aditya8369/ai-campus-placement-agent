"""Tests for admin bulk company CSV import, validation preview, exports, and audit log (#1137)."""

import csv
import importlib.util
import io
import json
import sqlite3
import sys
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Lightweight fallback stubs when running core tests without optional runtime deps installed.
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

if not HAS_FLASK and "utils.database" not in sys.modules:
    db_stub = types.ModuleType("utils.database")
    db_stub.get_db_connection = lambda: sqlite3.connect(":memory:")
    sys.modules["utils.database"] = db_stub

from db.migrations import _migration_022_company_csv_import  # noqa: E402
from utils.company_csv_import_service import (  # noqa: E402
    MAX_COMPANY_NAME_LENGTH,
    MAX_ELIGIBILITY_LENGTH,
    MAX_NOTES_LENGTH,
    apply_company_csv_import,
    ensure_company_import_audit_table,
    export_companies_to_csv,
    export_preview_issues_csv,
    generate_company_import_template_csv,
    get_company_import_audit_logs,
    parse_and_preview_company_csv,
    sanitize_csv_export_cell,
)


def _create_isolated_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    ensure_company_import_audit_table(conn)
    return conn


def _seed_existing_company(conn: sqlite3.Connection, name: str = "Google") -> str:
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO company_profiles (
            id, company_name, industry, website_url, hiring_tier,
            hiring_workflow_json, primary_tech_stack_json, eligibility, notes, is_active
        ) VALUES (?, ?, 'Technology', 'https://google.com', 'Tier 1', '["Phone Screen"]', '[]', 'CGPA >= 8.0', 'Old note', 1)
        """,
        ("comp_existing_1", name),
    )
    conn.commit()
    return "comp_existing_1"


class TestCompanyCsvValidationAndPreview(unittest.TestCase):
    """Verifies CSV validation, duplicate classification, limits, and non-mutating preview."""

    def setUp(self):
        self.conn = _create_isolated_db()
        _seed_existing_company(self.conn, "Google")

    def tearDown(self):
        self.conn.close()

    def test_preview_classifies_valid_duplicate_and_invalid_without_writing_db(self):
        too_long_name = "X" * (MAX_COMPANY_NAME_LENGTH + 1)
        too_long_elig = "E" * (MAX_ELIGIBILITY_LENGTH + 1)
        too_long_notes = "N" * (MAX_NOTES_LENGTH + 1)
        csv_text = (
            "name,website,rounds,eligibility,notes\n"
            "Acme Robotics,https://acme.example.com,OA | Tech 1 | HR,CGPA >= 7.5,Campus visit\n"
            "google,https://about.google,DSA | System Design,CGPA >= 8.5,Updated note\n"
            "Acme Robotics,https://acme-dup.example.com,Coding | HR,Any,Repeated in file\n"
            ",https://noname.example.com,OA,,Missing name row\n"
            "BadScriptCorp,javascript:alert(1),OA,,Malicious URL\n"
            "BadHostCorp,not-a-valid-url,OA,,Malformed URL\n"
            f"{too_long_name},https://long.example.com,OA,,Too long name\n"
            f"LongEligCorp,https://elig.example.com,OA,{too_long_elig},Too long elig\n"
            f"LongNotesCorp,https://notes.example.com,OA,All,{too_long_notes}\n"
        )

        preview = parse_and_preview_company_csv(csv_text, conn=self.conn)
        self.assertTrue(preview["success"])
        self.assertEqual(preview["total_rows"], 9)
        self.assertEqual(preview["valid_count"], 1)
        self.assertEqual(preview["duplicate_count"], 2)
        self.assertEqual(preview["invalid_count"], 6)

        self.assertEqual(preview["valid_rows"][0]["name"], "Acme Robotics")
        self.assertEqual(preview["valid_rows"][0]["rounds"], ["OA", "Tech 1", "HR"])

        dup_sources = {d["duplicate_source"] for d in preview["duplicate_rows"]}
        self.assertEqual(dup_sources, {"database", "csv"})

        reasons = [row["reason"] for row in preview["invalid_rows"]]
        self.assertTrue(any("Missing required company name" in r for r in reasons))
        self.assertTrue(any("http:// or https://" in r for r in reasons))
        self.assertTrue(any("Exceeds" in r or "exceeds" in r for r in reasons))

        # Confirm NOTHING was modified in company_profiles during preview
        count = self.conn.execute("SELECT COUNT(*) FROM company_profiles").fetchone()[0]
        self.assertEqual(count, 1)

    def test_file_size_and_row_count_limits_enforced(self):
        oversized = b"name,website\n" + (b"A Corp,https://a.example.com\n" * 100)
        too_big_res = parse_and_preview_company_csv(oversized, conn=self.conn, max_bytes=100)
        self.assertFalse(too_big_res["success"])
        self.assertIn("exceeds maximum allowed size", too_big_res["error"])

        many_rows = "name,website\n" + "\n".join(
            f"Company {i},https://c{i}.example.com" for i in range(12)
        )
        too_many_res = parse_and_preview_company_csv(many_rows, conn=self.conn, max_rows=5)
        self.assertFalse(too_many_res["success"])
        self.assertIn("exceeds maximum limit of 5 rows", too_many_res["error"])

    def test_missing_header_empty_or_bad_encoding_rejected(self):
        self.assertFalse(parse_and_preview_company_csv("", conn=self.conn)["success"])
        self.assertFalse(parse_and_preview_company_csv(b"\xff\xfe\x00\x00", conn=self.conn)["success"])
        bad_header = parse_and_preview_company_csv("website,notes\nhttps://a.com,hi\n", conn=self.conn)
        self.assertFalse(bad_header["success"])
        self.assertIn("Missing required 'name' column", bad_header["error"])


class TestCompanyCsvApplyAndExports(unittest.TestCase):
    """Verifies skip vs update duplicate strategies, audit logs, and CSV injection sanitization."""

    def setUp(self):
        self.conn = _create_isolated_db()
        _seed_existing_company(self.conn, "Google")

    def tearDown(self):
        self.conn.close()

    def test_apply_skip_strategy_creates_valid_skips_duplicates_and_logs(self):
        csv_text = (
            "name,website,rounds,eligibility,notes\n"
            "FinCloud Labs,https://fincloud.example.com,Coding | HR,CGPA >= 7.0,PPO track\n"
            "Google,https://new-google.example.com,OA | Tech,CGPA >= 9.0,Should skip\n"
            "InvalidURLCo,ftp://bad.example.com,OA,All,Invalid proto\n"
        )
        result = apply_company_csv_import(
            csv_content=csv_text,
            admin_id="officer_1",
            duplicate_strategy="skip",
            ip_address="127.0.0.1",
            filename="campus_companies.csv",
            conn=self.conn,
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["created_count"], 1)
        self.assertEqual(result["updated_count"], 0)
        self.assertEqual(result["skipped_count"], 1)
        self.assertEqual(result["invalid_count"], 1)

        # FinCloud Labs created with eligibility and notes
        fin = self.conn.execute(
            "SELECT * FROM company_profiles WHERE company_name = 'FinCloud Labs'"
        ).fetchone()
        self.assertIsNotNone(fin)
        self.assertEqual(fin["website_url"], "https://fincloud.example.com")
        self.assertEqual(json.loads(fin["hiring_workflow_json"]), ["Coding", "HR"])
        self.assertEqual(fin["eligibility"], "CGPA >= 7.0")
        self.assertEqual(fin["notes"], "PPO track")

        # Existing Google remained untouched under skip
        google = self.conn.execute(
            "SELECT * FROM company_profiles WHERE id = 'comp_existing_1'"
        ).fetchone()
        self.assertEqual(google["website_url"], "https://google.com")
        self.assertEqual(google["notes"], "Old note")

        # Audit log recorded
        logs = get_company_import_audit_logs(conn=self.conn)
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["admin_id"], "officer_1")
        self.assertEqual(logs[0]["duplicate_strategy"], "skip")
        self.assertEqual(logs[0]["created_count"], 1)
        self.assertEqual(logs[0]["skipped_count"], 1)

    def test_apply_update_strategy_updates_existing_and_intra_csv_duplicates(self):
        csv_text = (
            "name,website,rounds,eligibility,notes\n"
            "Google,https://careers.google.com,OA -> DSA -> Googleyness,CGPA >= 8.5,2026 Drive\n"
            "Stripe,https://stripe.example.com,Coding | System Design,CGPA >= 7.5,First note\n"
            "Stripe,https://stripe.com,Coding | Architecture | HR,CGPA >= 8.0,Updated note\n"
        )
        result = apply_company_csv_import(
            csv_content=csv_text,
            admin_id="officer_2",
            duplicate_strategy="update",
            conn=self.conn,
        )
        self.assertTrue(result["success"])
        self.assertEqual(result["created_count"], 1)
        self.assertEqual(result["updated_count"], 2)
        self.assertEqual(result["skipped_count"], 0)

        google = self.conn.execute(
            "SELECT * FROM company_profiles WHERE LOWER(company_name) = 'google'"
        ).fetchone()
        self.assertEqual(google["website_url"], "https://careers.google.com")
        self.assertEqual(json.loads(google["hiring_workflow_json"]), ["OA", "DSA", "Googleyness"])
        self.assertEqual(google["eligibility"], "CGPA >= 8.5")
        self.assertEqual(google["notes"], "2026 Drive")

        stripe = self.conn.execute(
            "SELECT * FROM company_profiles WHERE LOWER(company_name) = 'stripe'"
        ).fetchone()
        self.assertEqual(stripe["website_url"], "https://stripe.com")
        self.assertEqual(stripe["notes"], "Updated note")

    def test_invalid_duplicate_strategy_raises(self):
        with self.assertRaises(ValueError):
            apply_company_csv_import("name\nAcme\n", admin_id="a1", duplicate_strategy="overwrite", conn=self.conn)

    def test_csv_injection_neutralized_in_exports(self):
        self.assertEqual(sanitize_csv_export_cell("=CMD()"), "'=CMD()")
        self.assertEqual(sanitize_csv_export_cell("+1+1"), "'+1+1")
        self.assertEqual(sanitize_csv_export_cell("-2+3"), "'-2+3")
        self.assertEqual(sanitize_csv_export_cell("@SUM(1)"), "'@SUM(1)")
        self.assertEqual(sanitize_csv_export_cell(" =1+1"), "' =1+1")

        # Seed a dangerous-looking note in DB and verify export neutralizes it
        self.conn.execute(
            """
            INSERT INTO company_profiles (
                id, company_name, industry, website_url, hiring_tier,
                hiring_workflow_json, primary_tech_stack_json, eligibility, notes, is_active
            ) VALUES ('comp_inj', '=EvilCorp', 'Tech', 'https://evil.example.com', 'Tier 1', '["+OA"]', '[]', '-CGPA', '@note', 1)
            """
        )
        self.conn.commit()
        exported = export_companies_to_csv(conn=self.conn)
        rows = list(csv.reader(io.StringIO(exported)))
        evil_row = next(r for r in rows if "EvilCorp" in r[0])
        self.assertTrue(evil_row[0].startswith("'="))
        self.assertTrue(evil_row[2].startswith("'+"))
        self.assertTrue(evil_row[3].startswith("'-"))
        self.assertTrue(evil_row[4].startswith("'@"))

        issues_csv = export_preview_issues_csv(
            invalid_rows=[{"row_number": 2, "status": "invalid", "name": "=BadCo", "reason": "=Reason"}]
        )
        issue_rows = list(csv.reader(io.StringIO(issues_csv)))
        self.assertTrue(issue_rows[1][2].startswith("'="))
        self.assertTrue(issue_rows[1][7].startswith("'="))

    def test_template_and_migration_022_idempotent(self):
        tpl = generate_company_import_template_csv()
        parsed = list(csv.reader(io.StringIO(tpl)))
        self.assertEqual(parsed[0], ["name", "website", "rounds", "eligibility", "notes"])
        self.assertGreaterEqual(len(parsed), 2)

        legacy = sqlite3.connect(":memory:")
        try:
            cur = legacy.cursor()
            cur.execute("CREATE TABLE company_profiles (id TEXT PRIMARY KEY, company_name TEXT UNIQUE NOT NULL)")
            _migration_022_company_csv_import(cur)
            _migration_022_company_csv_import(cur)
            legacy.commit()
            cols = {r[1] for r in cur.execute("PRAGMA table_info(company_profiles)").fetchall()}
            self.assertIn("eligibility", cols)
            self.assertIn("notes", cols)
        finally:
            legacy.close()


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestAdminCompanyCsvImportRoutes(unittest.TestCase):
    """Route-level RBAC, preview-before-confirm, confirm, export, and audit log tests."""

    def test_admin_only_rbac_and_full_import_flow(self):
        from app import app
        from utils.company_profile_manager import ensure_company_profiles_table
        from utils.database import get_db_connection

        app.config["TESTING"] = True
        with get_db_connection() as conn:
            ensure_company_profiles_table(conn)
            ensure_company_import_audit_table(conn)
            conn.execute("DELETE FROM company_import_audit_logs")
            conn.execute("DELETE FROM company_profiles WHERE company_name IN ('RouteTestCo', 'RouteDupCo')")
            conn.commit()

        csv_payload = (
            "name,website,rounds,eligibility,notes\n"
            "RouteTestCo,https://routetest.example.com,OA | Interview,CGPA >= 7.5,Test note\n"
            "InvalidCo,javascript:alert(1),OA,All,Bad url\n"
        )

        # Anonymous user denied on all endpoints
        with app.test_client() as anon:
            self.assertEqual(anon.get("/admin/companies/import").status_code, 403)
            self.assertEqual(anon.post("/api/admin/companies/import/preview", json={"csv_content": csv_payload}).status_code, 403)
            self.assertEqual(anon.post("/api/admin/companies/import/confirm", json={"csv_content": csv_payload}).status_code, 403)
            self.assertEqual(anon.get("/admin/companies/export.csv").status_code, 403)

        # Authenticated admin workflow: preview (no write) -> confirm=false rejected -> confirm=true writes
        with app.test_client() as admin_client:
            with admin_client.session_transaction() as sess:
                sess["user_id"] = "admin_csv_1"
                sess["is_admin"] = True
                sess["user_role"] = "admin"

            page = admin_client.get("/admin/companies/import")
            self.assertEqual(page.status_code, 200)

            preview_res = admin_client.post(
                "/api/admin/companies/import/preview",
                json={"csv_content": csv_payload},
            )
            self.assertEqual(preview_res.status_code, 200)
            preview_data = preview_res.get_json()
            self.assertEqual(preview_data["valid_count"], 1)
            self.assertEqual(preview_data["invalid_count"], 1)

            with get_db_connection() as conn:
                exists_before = conn.execute(
                    "SELECT COUNT(*) FROM company_profiles WHERE company_name = 'RouteTestCo'"
                ).fetchone()[0]
                self.assertEqual(exists_before, 0)

            unconfirmed = admin_client.post(
                "/api/admin/companies/import/confirm",
                json={"csv_content": csv_payload, "confirm": False},
            )
            self.assertEqual(unconfirmed.status_code, 400)

            confirmed = admin_client.post(
                "/api/admin/companies/import/confirm",
                json={"csv_content": csv_payload, "confirm": True, "duplicate_strategy": "skip"},
            )
            self.assertEqual(confirmed.status_code, 200)
            conf_data = confirmed.get_json()
            self.assertEqual(conf_data["created_count"], 1)
            self.assertEqual(conf_data["invalid_count"], 1)

            audit_res = admin_client.get("/api/admin/companies/import/audit-logs")
            self.assertEqual(audit_res.status_code, 200)
            self.assertGreaterEqual(len(audit_res.get_json()["audit_logs"]), 1)

            export_res = admin_client.get("/admin/companies/export.csv")
            self.assertEqual(export_res.status_code, 200)
            self.assertIn(b"RouteTestCo", export_res.data)


if __name__ == "__main__":
    unittest.main()
