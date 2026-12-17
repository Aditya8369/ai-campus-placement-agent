"""
Unit tests verifying #1497 company profile JSON schema strictness, typo detection,
CI pipeline enforcement, and CONTRIBUTING.md documentation.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.company_data_validator import main as validator_cli_main, validate_company_file  # noqa: E402
from utils.company_schema_validator import SCHEMA_PATH, validate_companies_data  # noqa: E402


def _sample_valid_profile() -> dict:
    return {
        "overview": "ExampleCorp builds scalable distributed systems and developer tools.",
        "hiring_process": "Online Assessment -> Technical Round 1 -> Technical Round 2 -> HR Round",
        "technical_rounds": "Covers Data Structures, Algorithms, SQL, and REST API design.",
        "hr_rounds": "Evaluates communication, ownership, and team collaboration.",
        "frequent_topics": ["DSA", "Trees", "SQL"],
        "required_skills": ["Python", "Problem Solving"],
        "prep_tips": "Practice medium coding problems and articulate trade-offs clearly.",
        "eligibility": "Minimum 6.5 CGPA with zero active backlogs.",
        "last_updated": "2026-12-01",
        "source": "ExampleCorp Careers (https://careers.examplecorp.com/students)",
        "source_name": "ExampleCorp Careers",
        "source_url": "https://careers.examplecorp.com/students",
        "min_cgpa": 6.5,
        "max_backlogs": 0,
        "branches": ["CS", "IT"],
        "is_verified": True,
        "verification_status": "verified",
    }


class TestCompanyProfileSchemaCI1497(unittest.TestCase):
    def test_schema_enforces_strict_properties_and_required_fields(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        company_def = schema["definitions"]["CompanyProfile"]
        self.assertIs(company_def.get("additionalProperties"), False)
        for req in (
            "overview",
            "hiring_process",
            "technical_rounds",
            "hr_rounds",
            "frequent_topics",
            "required_skills",
            "prep_tips",
            "eligibility",
            "last_updated",
            "source",
            "source_name",
            "source_url",
        ):
            self.assertIn(req, company_def["required"])

    def test_real_companies_json_passes_both_validators_and_cli(self):
        companies_path = PROJECT_ROOT / "data" / "companies.json"
        raw_text = companies_path.read_text(encoding="utf-8")
        data = json.loads(raw_text)

        schema_errors = validate_companies_data(data, raw_json=raw_text)
        self.assertEqual(schema_errors, [], f"Schema errors: {[str(e) for e in schema_errors]}")

        file_result = validate_company_file(companies_path, strict=True)
        self.assertTrue(file_result.is_valid, f"Validator errors: {file_result.errors}")
        self.assertEqual(validator_cli_main([str(companies_path), "--strict", "--quiet"]), 0)

    def test_typo_in_field_name_fails_schema_validator_and_cli(self):
        bad_profile = _sample_valid_profile()
        bad_profile["min_cga"] = 7.0  # Typo for min_cgpa
        bad_profile["branchs"] = ["CS"]  # Typo for branches
        payload = {"TypoCorp": bad_profile}

        schema_errors = validate_companies_data(payload)
        unknown_fields = {e.field: e for e in schema_errors if e.error_type == "unknown_field"}
        self.assertIn("min_cga", unknown_fields)
        self.assertIn("min_cgpa", str(unknown_fields["min_cga"]))
        self.assertIn("branchs", unknown_fields)
        self.assertIn("branches", str(unknown_fields["branchs"]))

        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_file = Path(tmp_dir) / "typo_company.json"
            temp_file.write_text(json.dumps(payload), encoding="utf-8")

            file_result = validate_company_file(temp_file, strict=True)
            self.assertFalse(file_result.is_valid)
            cli_unknown = {e.field for e in file_result.errors if e.error_type == "unknown_field"}
            self.assertEqual(cli_unknown, {"min_cga", "branchs"})

            proc = subprocess.run(
                [sys.executable, "scripts/validate_company_data.py", str(temp_file), "--strict", "--quiet"],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)

    def test_duplicate_entries_fail_cli_validator(self):
        dup_payload = {
            "AlphaTech": _sample_valid_profile(),
            "alphatech": _sample_valid_profile(),
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_file = Path(tmp_dir) / "dup_companies.json"
            temp_file.write_text(json.dumps(dup_payload), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, "scripts/validate_company_data.py", str(temp_file), "--strict", "--quiet"],
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1)

    def test_bool_as_number_and_invalid_calendar_date_rejected(self):
        bad_profile = _sample_valid_profile()
        bad_profile["min_cgpa"] = True
        bad_profile["max_backlogs"] = -1
        bad_profile["last_updated"] = "2026-02-30"

        schema_errors = validate_companies_data({"BadTypesCorp": bad_profile})
        err_fields = {e.field for e in schema_errors}
        self.assertIn("min_cgpa", err_fields)
        self.assertIn("max_backlogs", err_fields)
        self.assertIn("last_updated", err_fields)

    def test_ci_workflow_and_contributing_docs_configured(self):
        ci_yml = (PROJECT_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("scripts/validate_company_data.py --strict", ci_yml)

        contributing = (PROJECT_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("How to Add a New Company", contributing)
        self.assertIn("data/schemas/company.schema.json", contributing)
        self.assertIn("additionalProperties", contributing)
        self.assertIn("scripts/validate_company_data.py --strict", contributing)


if __name__ == "__main__":
    unittest.main()
