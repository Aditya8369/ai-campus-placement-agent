"""
Verification tests for docs/data-dictionary.md (#1994).

Checks:
1. docs/data-dictionary.md exists and matches live introspected SQLite schema via
   scripts/generate_data_dictionary.py --check.
2. Every database table and column across migrations, db/ + utils/ DDLs, and
   runtime upgraders is listed with Type, Constraints, and Meaning.
3. Foreign keys and database indexes are documented globally and per table.
4. Sensitive/PII columns are explicitly marked in both table rows and the
   Sensitive Columns Index (Privacy Audit).
5. Validation fails cleanly when a column exists in the database but is missing
   from the documented markdown (and when the file is out of date).
6. CONTRIBUTING.md links to docs/data-dictionary.md.
"""

from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts import generate_data_dictionary as gdd  # noqa: E402

DATA_DICTIONARY_PATH = PROJECT_ROOT / "docs" / "data-dictionary.md"
CONTRIBUTING_PATH = PROJECT_ROOT / "CONTRIBUTING.md"


class TestDataDictionary1994(unittest.TestCase):
    """Acceptance tests for Issue #1994 (docs/data-dictionary.md)."""

    def test_canonical_data_dictionary_exists_and_passes_check(self) -> None:
        self.assertTrue(DATA_DICTIONARY_PATH.is_file(), "Missing docs/data-dictionary.md")
        ok, msg = gdd.check_data_dictionary_freshness(output_path=DATA_DICTIONARY_PATH)
        self.assertTrue(ok, msg)
        self.assertEqual(gdd.main(["--check", "--output", str(DATA_DICTIONARY_PATH)]), 0)
        self.assertEqual(gdd.main(["--check"]), 0)

    def test_every_database_column_type_constraint_and_meaning_documented(self) -> None:
        schema = gdd.introspect_schema(PROJECT_ROOT)
        self.assertGreaterEqual(len(schema), 190)

        doc_text = DATA_DICTIONARY_PATH.read_text(encoding="utf-8")
        missing = gdd.find_undocumented_columns(schema, doc_text)
        self.assertEqual(missing, [], f"Undocumented DB columns in docs/data-dictionary.md: {missing}")

        # Verify column table header explicitly exposes Constraints & Meaning
        self.assertIn(
            "| Column | Type | Constraints | Nullable | Default | PK | Sensitive (PII) | Retention / Deletion | Meaning |",
            doc_text,
        )
        # Spot-check real constraint formatting on users & interviews
        self.assertIn("| `email` | `TEXT` | `NOT NULL, UNIQUE, COLLATE NOCASE` |", doc_text)
        self.assertIn("| `analysis_id` | `TEXT` | `NOT NULL, FOREIGN KEY -> analyses.id` |", doc_text)

    def test_foreign_keys_and_indexes_are_documented(self) -> None:
        schema = gdd.introspect_schema(PROJECT_ROOT)
        doc_text = DATA_DICTIONARY_PATH.read_text(encoding="utf-8")

        self.assertIn("## Foreign Keys & Relationships", doc_text)
        self.assertIn("## Database Indexes", doc_text)

        for tbl_name, tbl_info in schema.items():
            for fk in tbl_info["foreign_keys"]:
                self.assertIn(
                    f"| [`{tbl_name}`](#{tbl_name}) | `{fk['column']}` | `{fk['references_table']}({fk['references_column']})` |",
                    doc_text,
                    f"Missing FK {tbl_name}.{fk['column']} -> {fk['references']} in docs/data-dictionary.md",
                )
            for idx in tbl_info["indexes"]:
                self.assertIn(
                    f"`{idx['name']}`",
                    doc_text,
                    f"Missing index {idx['name']} on {tbl_name} in docs/data-dictionary.md",
                )

    def test_sensitive_columns_marked_for_privacy_audit(self) -> None:
        doc_text = DATA_DICTIONARY_PATH.read_text(encoding="utf-8")
        self.assertIn("## Sensitive Columns Index (Privacy Audit)", doc_text)

        for tbl, col in (
            ("users", "email"),
            ("users", "password_hash"),
            ("student_profiles", "phone"),
            ("auth_sessions", "token_hash"),
            ("failed_login_attempts", "ip_address"),
            ("security_activity_log", "ip_masked"),
            ("analyses", "results_json"),
            ("job_applications", "recruiter_email"),
        ):
            self.assertIn(f"| [`{tbl}`](#{tbl}) | `{col}` |", doc_text)

    def test_fails_when_database_column_is_missing_from_document(self) -> None:
        schema = gdd.introspect_schema(PROJECT_ROOT)
        doc_text = DATA_DICTIONARY_PATH.read_text(encoding="utf-8")

        # 1. Inject an undocumented column into an in-memory DB schema snapshot
        augmented_schema = copy.deepcopy(schema)
        augmented_schema["users"]["columns"].append(
            {"name": "undocumented_secret_col", "type": "TEXT"}
        )
        missing = gdd.find_undocumented_columns(augmented_schema, doc_text)
        self.assertEqual(missing, ["users.undocumented_secret_col"])

        # 2. Removing an existing column line from a copy fails --check CLI
        with tempfile.TemporaryDirectory() as td:
            stale_doc = Path(td) / "data-dictionary.md"
            stale_doc.write_text(
                doc_text.replace("| `email` | `TEXT` |", "| `removed_email` | `TEXT` |", 1),
                encoding="utf-8",
            )
            self.assertEqual(gdd.main(["--check", "--output", str(stale_doc)]), 1)

    def test_contributing_links_to_data_dictionary(self) -> None:
        contrib = CONTRIBUTING_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/data-dictionary.md", contrib)


if __name__ == "__main__":
    unittest.main()
