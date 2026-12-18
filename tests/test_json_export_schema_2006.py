"""Tests for Issue #2006: JSON export schema_version, JSON Schema validation, and versioning policy."""

import json
import sqlite3
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

try:
    import flask  # noqa: F401
except ImportError:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.request = None
    _flask_stub.jsonify = lambda *a, **kw: None
    _flask_stub.flash = lambda *a, **kw: None
    _flask_stub.redirect = lambda *a, **kw: None
    _flask_stub.url_for = lambda *a, **kw: ""
    _flask_stub.make_response = lambda *a, **kw: None
    _flask_stub.render_template = lambda *a, **kw: ""
    _flask_stub.session = {}
    sys.modules["flask"] = _flask_stub

from utils.analysis_export_service import (
    CURRENT_EXPORT_VERSION,
    build_analysis_export_payload,
    export_analysis_to_json,
)
from utils.coding_export_service import CodingSolutionsExportService
from utils.export_schema_validator import (
    SCHEMAS_DIR,
    ExportSchemaValidationError,
    detect_breaking_schema_changes,
    validate_export_against_schema,
)
from utils.interview_question_journal import export_journal_json
from utils.offer_clause_auditor import export_offer_checklist
from utils.referral_log_service import export_referrals_json
from utils.student_data_exporter import (
    STUDENT_EXPORT_SCHEMA_VERSION,
    build_student_data_export_manifest,
    stream_student_data_json_chunks,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestJsonExportSchemaVersioning(unittest.TestCase):
    def test_analysis_report_export_matches_json_schema(self):
        sample_analysis = {
            "id": "ana-2006",
            "company_name": "Acme Corp",
            "job_title": "Backend Engineer",
            "resume_filename": "resume.pdf",
            "created_at": "2026-12-16T08:00:00+00:00",
            "results": {
                "resume_analysis": {
                    "ats_score": 84,
                    "summary": "Solid Python backend profile.",
                    "strengths": ["FastAPI", "PostgreSQL"],
                    "weaknesses": ["Add load test metrics"],
                    "grammar_suggestions": [],
                    "formatting_suggestions": [],
                },
                "job_match": {
                    "match_percentage": 80,
                    "top_5_resume_changes": ["Highlight latency numbers"],
                },
                "skill_gap": [
                    {
                        "skill": "Redis",
                        "importance": "High",
                        "learning_time": "1 week",
                        "priority": "High",
                    }
                ],
                "learning_roadmap": [
                    {"week": "Week 1", "estimated_hours": 8, "topics": ["Redis caching"]}
                ],
                "interview_questions": {"technical": ["Explain SQL indexing."]},
            },
        }
        raw_json = export_analysis_to_json(sample_analysis)
        parsed = json.loads(raw_json)
        self.assertEqual(parsed["schema_version"], CURRENT_EXPORT_VERSION)
        schema_path = SCHEMAS_DIR / "analysis_report_export.schema.json"
        self.assertEqual(validate_export_against_schema(parsed, schema_path), [])

        # Customized export preserves schema_version and stays valid
        custom_payload = build_analysis_export_payload(
            sample_analysis,
            customization={"included_sections": ["scores", "summary"]},
        )
        self.assertEqual(custom_payload["schema_version"], CURRENT_EXPORT_VERSION)
        self.assertEqual(validate_export_against_schema(custom_payload, schema_path), [])

        # Breaking the schema raises validation error
        broken = dict(parsed)
        broken.pop("schema_version")
        with self.assertRaises(ExportSchemaValidationError):
            validate_export_against_schema(broken, schema_path)

    def test_student_personal_data_export_and_stream_match_json_schema(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "export_test.db"

            @contextmanager
            def _temp_conn():
                conn = sqlite3.connect(str(db_file))
                conn.row_factory = sqlite3.Row
                try:
                    yield conn
                finally:
                    conn.close()

            with patch("utils.student_data_exporter.get_db_connection", side_effect=_temp_conn):
                manifest = build_student_data_export_manifest("student_2006")
                streamed_str = "".join(stream_student_data_json_chunks("student_2006"))
                streamed = json.loads(streamed_str)

            schema_path = SCHEMAS_DIR / "student_data_export.schema.json"
            self.assertEqual(manifest["schema_version"], STUDENT_EXPORT_SCHEMA_VERSION)
            self.assertEqual(streamed["schema_version"], STUDENT_EXPORT_SCHEMA_VERSION)
            self.assertEqual(validate_export_against_schema(manifest, schema_path), [])
            self.assertEqual(validate_export_against_schema(streamed, schema_path), [])

    def test_coding_solutions_and_utility_exports_include_schema_version(self):
        with patch.object(CodingSolutionsExportService, "list_student_solutions", return_value=[]):
            svc = CodingSolutionsExportService()
            coding_payload = svc.export_solutions_as_json("student_2006")
        self.assertEqual(coding_payload["schema_version"], "1.0")
        self.assertEqual(
            validate_export_against_schema(coding_payload, SCHEMAS_DIR / "coding_solutions_export.schema.json"),
            [],
        )

        # Interview export schema & route wiring
        interview_sample = {
            "schema_version": "1.0",
            "analysis_id": "ana-2006",
            "company_name": "Acme",
            "completed": True,
            "total_questions": 2,
            "answers_recorded": 2,
            "session_summary": {"average_score": 8.5},
            "transcript": [],
        }
        self.assertEqual(
            validate_export_against_schema(interview_sample, SCHEMAS_DIR / "interview_export.schema.json"),
            [],
        )
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        self.assertIn('"schema_version": "1.0"', interview_py)

        # Additional standalone JSON exports include schema_version
        ref_data = json.loads(export_referrals_json([{"company": "Acme"}], followup_days=5))
        self.assertEqual(ref_data["schema_version"], "1.0")

        journal_data = json.loads(export_journal_json({"entries": [], "practice_items": []}))
        self.assertEqual(journal_data["schema_version"], "1.0")

        offer_json, _, _ = export_offer_checklist({"findings": [], "overall_risk": "low"}, export_format="json")
        self.assertEqual(json.loads(offer_json)["schema_version"], "1.0")

    def test_breaking_changes_require_version_bump_and_changelog_entry(self):
        base_schema = json.loads((SCHEMAS_DIR / "interview_export.schema.json").read_text(encoding="utf-8"))

        # Simulate breaking change (dropping required field 'transcript') WITHOUT version bump
        unbumped = json.loads(json.dumps(base_schema))
        unbumped["required"] = [k for k in unbumped["required"] if k != "transcript"]
        res_unbumped = detect_breaking_schema_changes(base_schema, unbumped, changelog_text="## [Unreleased]")
        self.assertTrue(res_unbumped["is_breaking"])
        self.assertFalse(res_unbumped["version_bumped"])
        self.assertFalse(res_unbumped["policy_compliant"])

        # Same breaking change WITH version bump to 2.0, but MISSING changelog mention -> still fails policy
        bumped_no_log = json.loads(json.dumps(unbumped))
        bumped_no_log["properties"]["schema_version"]["const"] = "2.0"
        res_no_log = detect_breaking_schema_changes(base_schema, bumped_no_log, changelog_text="Only 1.0 listed")
        self.assertTrue(res_no_log["is_breaking"])
        self.assertTrue(res_no_log["version_bumped"])
        self.assertFalse(res_no_log["changelog_updated"])
        self.assertFalse(res_no_log["policy_compliant"])

        # Same breaking change WITH both version bump AND changelog entry -> policy compliant
        res_compliant = detect_breaking_schema_changes(
            base_schema,
            bumped_no_log,
            changelog_text="### Changed\n- Export schema bumped to 2.0",
        )
        self.assertTrue(res_compliant["policy_compliant"])

    def test_documentation_and_changelog_cover_format_and_policy(self):
        doc_src = (REPO_ROOT / "docs" / "JSON_REPORT_EXPORT_SCHEMA.md").read_text(encoding="utf-8")
        changelog_src = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

        self.assertIn("schema_version", doc_src)
        self.assertIn("Versioning Policy", doc_src)
        self.assertIn("analysis_report_export.schema.json", doc_src)
        self.assertIn("student_data_export.schema.json", doc_src)
        self.assertIn("Breaking changes", doc_src)
        self.assertIn("#2006", changelog_src)
        self.assertIn("schema_version", changelog_src)


if __name__ == "__main__":
    unittest.main()
