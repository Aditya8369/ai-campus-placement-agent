import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from utils.analysis_export_service import (
    build_analysis_export_payload,
    export_analysis_to_json,
    export_analysis_to_markdown,
)
from utils.analysis_provenance import (
    UNKNOWN_VALUE,
    extract_result_provenance,
    stamp_result_provenance,
)
from utils.gemini import generate_json_response, get_last_used_model
from utils.llm.fake_provider import FakeLLMProvider
from utils.llm.service import use_provider
from utils.report_generator import sanitize_report_data


REPO_ROOT = Path(__file__).resolve().parent.parent


class AnalysisProvenance1999Tests(unittest.TestCase):
    def test_new_record_stamps_model_and_generation_date_and_ignores_later_config_changes(self):
        fake = FakeLLMProvider(
            model="gemini-2.5-pro-custom",
            default_response={
                "resume_analysis": {"ats_score": 88, "summary": "Strong backend resume"},
                "job_match": {"match_percentage": 85},
            },
        )
        with use_provider(fake):
            result_payload = generate_json_response("Return JSON", "Candidate resume", max_retries=0)
            used_model = get_last_used_model()

        self.assertEqual(used_model, "gemini-2.5-pro-custom")
        stamp_result_provenance(
            result_payload,
            model_name=used_model,
            generated_at="2026-12-16 09:30:00 UTC",
        )
        self.assertEqual(result_payload["model_name"], "gemini-2.5-pro-custom")
        self.assertEqual(result_payload["generated_at"], "2026-12-16 09:30:00 UTC")

        stored_record = {
            "id": "ana-new-001",
            "company_name": "Acme Corp",
            "target_role": "Backend Engineer",
            "resume_filename": "candidate.pdf",
            "created_at": "2026-12-16 09:30:01",
            "results": result_payload,
        }

        # Mutate active config model after storage; view/export must use the stored model, not config.
        with mock.patch.object(config, "GEMINI_MODEL", "different-future-model-9.0"):
            prov = extract_result_provenance(stored_record)
            self.assertEqual(prov["model_name"], "gemini-2.5-pro-custom")
            self.assertEqual(prov["generated_at"], "2026-12-16 09:30:00 UTC")
            self.assertFalse(prov["is_legacy"])

            export_payload = build_analysis_export_payload(stored_record)
            self.assertEqual(export_payload["metadata"]["model_name"], "gemini-2.5-pro-custom")
            self.assertEqual(export_payload["metadata"]["generated_at"], "2026-12-16 09:30:00 UTC")

            md_text = export_analysis_to_markdown(stored_record)
            self.assertIn("2026-12-16 09:30:00 UTC", md_text)
            self.assertIn("gemini-2.5-pro-custom", md_text)

            pdf_ready = sanitize_report_data(stored_record)
            self.assertEqual(pdf_ready["model_name"], "gemini-2.5-pro-custom")
            self.assertEqual(pdf_ready["generated_at"], "2026-12-16 09:30:00 UTC")

    def test_legacy_records_show_unknown_instead_of_guessing_current_model_or_time(self):
        legacy_with_db_timestamp = {
            "id": "ana-legacy-001",
            "company_name": "Legacy Corp",
            "resume_filename": "old_resume.pdf",
            "created_at": "2025-10-12 14:20:00",
            "results": {
                "resume_analysis": {"ats_score": 72, "summary": "Older saved result"},
                "job_match": {"match_percentage": 68},
            },
        }
        legacy_without_any_provenance = {
            "id": "ana-legacy-002",
            "company_name": "Older Corp",
            "resume_filename": "very_old.pdf",
            "results": {
                "resume_analysis": {"ats_score": 65, "summary": "Very old saved result"},
                "job_match": {"match_percentage": 60},
            },
        }

        with mock.patch.object(config, "GEMINI_MODEL", "gemini-2.5-flash"):
            prov1 = extract_result_provenance(legacy_with_db_timestamp)
            self.assertEqual(prov1["model_name"], UNKNOWN_VALUE)
            self.assertEqual(prov1["generated_at"], "2025-10-12 14:20:00")
            self.assertTrue(prov1["is_legacy"])

            prov2 = extract_result_provenance(legacy_without_any_provenance)
            self.assertEqual(prov2["model_name"], UNKNOWN_VALUE)
            self.assertEqual(prov2["generated_at"], UNKNOWN_VALUE)
            self.assertTrue(prov2["is_legacy"])

            # Verify JSON & Markdown exports report Unknown instead of current date or current config model
            parsed_json = json.loads(export_analysis_to_json(legacy_without_any_provenance))
            self.assertEqual(parsed_json["metadata"]["model_name"], "Unknown")
            self.assertEqual(parsed_json["metadata"]["generated_at"], "Unknown")
            self.assertEqual(parsed_json["metadata"]["created_at"], "Unknown")

            md_legacy = export_analysis_to_markdown(legacy_without_any_provenance)
            self.assertIn("- **Generated Date:** Unknown", md_legacy)
            self.assertIn("- **Model:** `Unknown`", md_legacy)

            pdf_legacy = sanitize_report_data(legacy_without_any_provenance)
            self.assertEqual(pdf_legacy["model_name"], "Unknown")
            self.assertEqual(pdf_legacy["generated_at"], "Unknown")
            self.assertEqual(pdf_legacy["created_at"], "Unknown")

    def test_sqlite_legacy_and_new_rows_round_trip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_provenance.db"
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            conn.execute(
                """
                CREATE TABLE analyses (
                    id TEXT PRIMARY KEY,
                    resume_filename TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    job_description TEXT,
                    results_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            new_results = {"resume_analysis": {"ats_score": 90}}
            stamp_result_provenance(
                new_results,
                model_name="gemini-2.5-flash",
                generated_at="2026-12-16 08:00:00 UTC",
            )
            legacy_results = {"resume_analysis": {"ats_score": 74}}

            conn.execute(
                "INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("ana-db-new", "new.pdf", "Google", "", json.dumps(new_results), "2026-12-16 08:00:00"),
            )
            conn.execute(
                "INSERT INTO analyses (id, resume_filename, company_name, job_description, results_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                ("ana-db-legacy", "old.pdf", "Infosys", "", json.dumps(legacy_results), "2025-09-01 11:15:00"),
            )
            conn.commit()

            new_row = dict(conn.execute("SELECT * FROM analyses WHERE id = ?", ("ana-db-new",)).fetchone())
            new_row["results"] = json.loads(new_row["results_json"])
            legacy_row = dict(conn.execute("SELECT * FROM analyses WHERE id = ?", ("ana-db-legacy",)).fetchone())
            legacy_row["results"] = json.loads(legacy_row["results_json"])
            conn.close()

        new_prov = extract_result_provenance(new_row)
        self.assertEqual(new_prov["model_name"], "gemini-2.5-flash")
        self.assertEqual(new_prov["generated_at"], "2026-12-16 08:00:00 UTC")

        legacy_prov = extract_result_provenance(legacy_row)
        self.assertEqual(legacy_prov["model_name"], "Unknown")
        self.assertEqual(legacy_prov["generated_at"], "2025-09-01 11:15:00")

    def test_templates_coordinator_db_and_pdf_report_include_provenance(self):
        coordinator_src = (REPO_ROOT / "agents" / "coordinator.py").read_text(encoding="utf-8")
        db_src = (REPO_ROOT / "utils" / "database.py").read_text(encoding="utf-8")
        route_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        dashboard_tpl = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        report_tpl = (REPO_ROOT / "templates" / "placement_report.html").read_text(encoding="utf-8")
        pdf_src = (REPO_ROOT / "utils" / "report_generator.py").read_text(encoding="utf-8")

        self.assertIn("stamp_result_provenance", coordinator_src)
        self.assertIn("extract_result_provenance", db_src)
        self.assertIn("result_provenance", route_src)
        self.assertIn("resultGeneratedDate", dashboard_tpl)
        self.assertIn("resultModelBadge", dashboard_tpl)
        self.assertIn("reportGeneratedDate", report_tpl)
        self.assertIn("reportModelName", report_tpl)
        self.assertIn("Generated Date:", pdf_src)
        self.assertIn("Model:", pdf_src)


if __name__ == "__main__":
    unittest.main()
