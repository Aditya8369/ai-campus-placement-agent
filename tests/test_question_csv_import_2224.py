"""Tests for Issue #2224: Admin Bulk Interview Questions CSV Import & Preview."""

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from utils.question_csv_import_service import (
    MAX_QUESTION_CSV_BYTES,
    apply_question_csv_import,
    generate_question_import_template_csv,
    parse_and_preview_question_csv,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None


class TestQuestionCsvImport2224(unittest.TestCase):
    def _copy_seed_questions(self, tmpdir: Path) -> Path:
        target = tmpdir / "interview_questions.json"
        shutil.copy(REPO_ROOT / "data" / "interview_questions.json", target)
        return target

    def test_preview_validates_columns_duplicates_and_length_without_mutating_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            qpath = self._copy_seed_questions(Path(tmpdir))
            before_count = len(json.loads(qpath.read_text(encoding="utf-8")))

            # Missing required column fails immediately
            missing_col = parse_and_preview_question_csv("question,category\nWhat is REST?,technical\n", data_path=qpath)
            self.assertFalse(missing_col["success"])
            self.assertIn("Missing required CSV column", missing_col["error"])

            csv_payload = "\n".join(
                [
                    "question,category,difficulty,company,tags",
                    "Explain how database B-tree indexes speed up range queries.,technical,Medium,Amazon,Databases|Indexing",
                    "Too short,technical,Easy,Google,General",
                    "Tell me about yourself.,hr,Easy,Infosys,Intro",  # duplicate of existing q_hr_001
                    "Explain how database B-tree indexes speed up range queries.,technical,Medium,Amazon,Repeat",  # duplicate in CSV
                    "Describe garbage collection generational tuning in JVM.,invalid_cat,Hard,Flipkart,Java",
                    "Design a URL shortener service with custom aliases.,technical,Expert,Microsoft,System Design",
                    "What trade-off did you make in your final-year project?,projects,Easy,,Missing Company",
                    f"{'A' * 410},behavioral,Medium,TCS,Long",
                ]
            )
            preview = parse_and_preview_question_csv(csv_payload, data_path=qpath)
            self.assertTrue(preview["success"])
            self.assertEqual(preview["valid_count"], 1)
            self.assertEqual(preview["duplicate_count"], 2)
            self.assertEqual(preview["invalid_count"], 5)
            self.assertEqual(preview["skipped_count"], 7)

            # Confirm file was untouched during dry-run preview
            after_preview_count = len(json.loads(qpath.read_text(encoding="utf-8")))
            self.assertEqual(before_count, after_preview_count)

            # Confirm reasons are reported for each skipped row
            reasons_joined = " | ".join(r["reason"] for r in preview["skipped_rows"])
            self.assertIn("too short", reasons_joined.lower())
            self.assertIn("duplicate of existing", reasons_joined.lower())
            self.assertIn("duplicate of csv row", reasons_joined.lower())
            self.assertIn("invalid category", reasons_joined.lower())
            self.assertIn("invalid difficulty", reasons_joined.lower())
            self.assertIn("missing company", reasons_joined.lower())
            self.assertIn("exceeds maximum length", reasons_joined.lower())

    def test_confirmed_import_writes_valid_rows_and_skips_bad_rows(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            qpath = self._copy_seed_questions(Path(tmpdir))
            before_count = len(json.loads(qpath.read_text(encoding="utf-8")))

            csv_payload = "\n".join(
                [
                    "question,category,difficulty,company",
                    "How do database connection pools prevent socket exhaustion under load?,technical,Medium,Flipkart",
                    "Bad?,technical,Easy,Flipkart",
                ]
            )
            result = apply_question_csv_import(csv_payload, data_path=qpath)
            self.assertTrue(result["success"])
            self.assertEqual(result["imported_count"], 1)
            self.assertEqual(result["skipped_count"], 1)

            saved = json.loads(qpath.read_text(encoding="utf-8"))
            self.assertEqual(len(saved), before_count + 1)
            imported = saved[-1]
            self.assertEqual(imported["company"], "Flipkart")
            self.assertIn("Flipkart", imported["tags"])
            self.assertEqual(imported["category"], "technical")
            self.assertEqual(imported["difficulty"], "Medium")

    def test_enforces_file_size_and_row_count_limits(self):
        oversized_bytes = b"question,category,difficulty,company\n" + (b"x" * (MAX_QUESTION_CSV_BYTES + 10))
        res_size = parse_and_preview_question_csv(oversized_bytes)
        self.assertFalse(res_size["success"])
        self.assertIn("exceeds maximum size limit", res_size["error"])

        many_rows = ["question,category,difficulty,company"] + [
            f"Explain concurrency locking strategy example number {i}.,technical,Easy,Acme"
            for i in range(10)
        ]
        res_rows = parse_and_preview_question_csv("\n".join(many_rows), max_rows=5)
        self.assertFalse(res_rows["success"])
        self.assertIn("exceeds maximum allowed row limit of 5", res_rows["error"])

    def test_template_generation_admin_routes_and_sri_wiring(self):
        tpl = generate_question_import_template_csv()
        self.assertIn("question,category,difficulty,company", tpl)

        html = (REPO_ROOT / "templates" / "admin_question_import.html").read_text(encoding="utf-8")
        self.assertIn("Bulk Import Interview Questions (CSV) (Admin) –", html)
        self.assertIn('id="qCsvPreviewForm"', html)
        self.assertIn('id="btnConfirmQuestionImport"', html)
        self.assertIn('integrity="sha384-', html)

        admin_py = (REPO_ROOT / "routes" / "admin.py").read_text(encoding="utf-8")
        for route_str in (
            "/admin/questions/import",
            "/admin/questions/import/template.csv",
            "/api/admin/questions/import/preview",
            "/api/admin/questions/import/confirm",
        ):
            self.assertIn(route_str, admin_py)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP admin endpoint tests")
    def test_admin_only_access_and_endpoint_flow(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmpdir:
            qpath = self._copy_seed_questions(Path(tmpdir))
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            client = app.test_client()

            self.assertEqual(client.get("/admin/questions/import").status_code, 403)
            self.assertEqual(
                client.post("/api/admin/questions/import/preview", json={"csv_content": "a"}).status_code,
                403,
            )

            with client.session_transaction() as sess:
                sess["role"] = "student"
            self.assertEqual(client.get("/admin/questions/import").status_code, 403)

            with client.session_transaction() as sess:
                sess["role"] = "admin"
                sess["user_id"] = "admin_2224"

            with patch("utils.question_csv_import_service.DEFAULT_QUESTIONS_PATH", qpath):
                self.assertEqual(client.get("/admin/questions/import").status_code, 200)
                csv_content = "question,category,difficulty,company\nHow does Redis eviction policy volatile-lru work?,technical,Medium,Swiggy\n"
                prev_res = client.post("/api/admin/questions/import/preview", json={"csv_content": csv_content})
                self.assertEqual(prev_res.status_code, 200)
                self.assertEqual(prev_res.get_json()["valid_count"], 1)

                conf_res = client.post(
                    "/api/admin/questions/import/confirm",
                    json={"csv_content": csv_content, "confirm": True},
                )
                self.assertEqual(conf_res.status_code, 200)
                self.assertEqual(conf_res.get_json()["imported_count"], 1)


if __name__ == "__main__":
    unittest.main()
