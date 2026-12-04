"""Tests for the database data dictionary generator and CI freshness check (#1145)."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow standalone unit test execution in minimal environments without python-dotenv.
if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from scripts import generate_data_dictionary as gdd  # noqa: E402


class TestDataDictionaryGenerator(unittest.TestCase):
    """Validate annotations, schema extraction, PII marking, and --check behavior."""

    def test_annotations_file_structure_and_retention_references(self) -> None:
        annotations_path = PROJECT_ROOT / "data" / "data_dictionary_annotations.json"
        self.assertTrue(annotations_path.is_file(), "Missing data_dictionary_annotations.json")

        data = json.loads(annotations_path.read_text(encoding="utf-8"))
        paths = data.get("retention_deletion_paths", {})
        self.assertIn("account_delete", paths)
        self.assertIn("analysis_delete", paths)
        self.assertIn("retention_policy", paths)
        self.assertIn("ip_anonymization", paths)

        for key, entry in paths.items():
            self.assertTrue(entry.get("label"), f"Missing label for retention key {key}")
            self.assertTrue(entry.get("mechanism"), f"Missing mechanism for retention key {key}")

        for table_name, table_meta in data.get("tables", {}).items():
            default_retention = table_meta.get("default_retention")
            if default_retention:
                self.assertIn(
                    default_retention,
                    paths,
                    f"Table {table_name} references unknown retention key {default_retention}",
                )

    def test_committed_data_dictionary_is_up_to_date(self) -> None:
        output_path = PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md"
        self.assertTrue(output_path.is_file(), "Missing docs/DATA_DICTIONARY.md")

        is_fresh, message = gdd.check_data_dictionary_freshness(output_path=output_path)
        self.assertTrue(is_fresh, message)
        self.assertEqual(gdd.main(["--check"]), 0)

    def test_every_introspected_table_and_column_is_documented(self) -> None:
        schema = gdd.introspect_schema(PROJECT_ROOT)
        self.assertGreater(len(schema), 50)

        doc_text = (PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md").read_text(encoding="utf-8")
        for table_name, table_info in schema.items():
            self.assertIn(f"## {table_name}\n", doc_text)
            for col in table_info["columns"]:
                self.assertIn(
                    f"| `{col['name']}` | `{col['type']}` |",
                    doc_text,
                    f"Missing column {table_name}.{col['name']} in docs/DATA_DICTIONARY.md",
                )

    def test_personal_data_columns_marked_and_linked_to_deletion_paths(self) -> None:
        annotations = json.loads(
            (PROJECT_ROOT / "data" / "data_dictionary_annotations.json").read_text(encoding="utf-8")
        )
        schema = gdd.introspect_schema(PROJECT_ROOT)
        annotated = gdd.annotate_schema(schema, annotations)

        users_cols = {c["name"]: c for c in annotated["tables"]["users"]["columns"]}
        for pii_col in ("id", "name", "email", "password_hash", "two_factor_secret", "google_sub"):
            self.assertTrue(users_cols[pii_col]["personal_data"], f"users.{pii_col} must be marked PII")
            self.assertEqual(users_cols[pii_col]["retention_ref"], "account_delete")

        self.assertFalse(users_cols["is_active"]["personal_data"])

        profile_cols = {c["name"]: c for c in annotated["tables"]["student_profiles"]["columns"]}
        self.assertTrue(profile_cols["phone"]["personal_data"])
        self.assertTrue(profile_cols["cgpa"]["personal_data"])

        session_cols = {c["name"]: c for c in annotated["tables"]["auth_sessions"]["columns"]}
        self.assertTrue(session_cols["token_hash"]["personal_data"])
        self.assertEqual(session_cols["token_hash"]["retention_ref"], "ephemeral_token")

        login_attempt_cols = {
            c["name"]: c for c in annotated["tables"]["failed_login_attempts"]["columns"]
        }
        self.assertTrue(login_attempt_cols["ip_address"]["personal_data"])
        self.assertEqual(login_attempt_cols["ip_address"]["retention_ref"], "ip_anonymization")

        doc_text = (PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md").read_text(encoding="utf-8")
        self.assertIn("/account/delete", doc_text)
        self.assertIn("delete_user_account_and_personal_data", doc_text)
        self.assertIn("utils/data_retention_service.py", doc_text)
        self.assertIn("ANONYMIZE_IPS", doc_text)

    def test_check_fails_when_file_missing_or_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_doc = Path(tmp_dir) / "DATA_DICTIONARY.md"

            # Missing file -> check must fail with exit code 1.
            self.assertEqual(gdd.main(["--check", "--output", str(temp_doc)]), 1)

            # Generate fresh copy -> check passes with exit code 0.
            self.assertEqual(gdd.main(["--output", str(temp_doc)]), 0)
            self.assertEqual(gdd.main(["--check", "--output", str(temp_doc)]), 0)

            # Corrupt/stale file -> check fails with exit code 1.
            temp_doc.write_text("# Outdated dictionary\n", encoding="utf-8")
            self.assertEqual(gdd.main(["--check", "--output", str(temp_doc)]), 1)


if __name__ == "__main__":
    unittest.main()
