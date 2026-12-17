import json
import os
import tempfile
import unittest
from pathlib import Path

from utils.skill_alias_service import (
    are_skills_equivalent,
    find_synonym_match_in_text,
    get_canonical_skill,
    reconcile_skills_with_matched_forms,
    validate_skill_aliases_file,
)


REPO_ROOT = Path(__file__).resolve().parent.parent
ALIASES_PATH = REPO_ROOT / "data" / "skill_aliases.json"
SCHEMA_PATH = REPO_ROOT / "data" / "schemas" / "skill_aliases.schema.json"


class SkillSynonymMatchingTests(unittest.TestCase):
    def test_curated_alias_file_and_schema_are_valid(self):
        summary = validate_skill_aliases_file(str(ALIASES_PATH))
        self.assertTrue(summary.get("valid"))
        self.assertGreaterEqual(summary.get("canonical_count", 0), 20)
        self.assertGreater(summary.get("alias_count", 0), 20)

        with SCHEMA_PATH.open("r", encoding="utf-8") as fh:
            schema = json.load(fh)
        self.assertEqual(schema.get("type"), "object")
        self.assertIn("aliases", schema.get("required", []))
        self.assertIn("version", schema.get("required", []))
        self.assertGreaterEqual(
            schema["properties"]["aliases"].get("minProperties", 0), 20
        )

    def test_custom_contributor_alias_file_and_conflict_validation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            valid_path = os.path.join(tmpdir, "custom_aliases.json")
            with open(valid_path, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "version": "1.0",
                        "aliases": {
                            "GraphQL": ["graphql", "gql"],
                            "FastAPI": ["fastapi", "fast api"],
                        },
                    },
                    fh,
                )

            loaded = validate_skill_aliases_file(valid_path)
            self.assertTrue(loaded["valid"])
            self.assertEqual(loaded["canonical_count"], 2)
            self.assertEqual(loaded["alias_count"], 4)

            match = find_synonym_match_in_text(
                "GraphQL",
                "Built microservices using GQL and FastAPI",
                data_path=valid_path,
            )
            self.assertIsNotNone(match)
            self.assertEqual(match["canonical"], "GraphQL")
            self.assertEqual(match["matched_form"], "GQL")
            self.assertTrue(match["via_synonym"])

            conflict_path = os.path.join(tmpdir, "conflict_aliases.json")
            with open(conflict_path, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "version": "1.0",
                        "aliases": {
                            "SkillOne": ["shared_alias"],
                            "SkillTwo": ["shared_alias"],
                        },
                    },
                    fh,
                )

            with self.assertRaises(ValueError):
                validate_skill_aliases_file(conflict_path)

    def test_common_abbreviations_resolve_and_report_matched_form(self):
        cases = [
            ("JavaScript", "Frontend engineered with JS and HTML", "JS"),
            ("Machine Learning", "Applied ML models in production", "ML"),
            ("PostgreSQL", "Managed relational data in Postgres", "Postgres"),
            ("Kubernetes", "Deployed services to k8s clusters", "k8s"),
            ("TypeScript", "Migrated codebase to TS", "TS"),
            ("Django", "Exposed REST endpoints with drf", "drf"),
            ("Natural Language Processing", "Built nlp pipelines", "nlp"),
            ("Scikit-Learn", "Trained classifiers using sklearn", "sklearn"),
        ]
        for target_skill, resume_text, expected_form in cases:
            with self.subTest(target_skill=target_skill, expected_form=expected_form):
                self.assertTrue(are_skills_equivalent(expected_form, target_skill))
                self.assertEqual(get_canonical_skill(expected_form), target_skill)
                match = find_synonym_match_in_text(target_skill, resume_text)
                self.assertIsNotNone(match)
                self.assertEqual(match["canonical"], target_skill)
                self.assertEqual(match["matched_form"], expected_form)
                self.assertTrue(match["via_synonym"])

    def test_reconcile_skills_with_matched_forms_rescues_missing_skills(self):
        result = reconcile_skills_with_matched_forms(
            matched_skills=["Python"],
            missing_skills=["JavaScript", "Machine Learning", "PostgreSQL", "Docker"],
            resume_text="Built backend in JS and Postgres with an ML pipeline",
        )
        self.assertIn("Python", result["matched_skills"])
        self.assertIn("JavaScript", result["matched_skills"])
        self.assertIn("Machine Learning", result["matched_skills"])
        self.assertIn("PostgreSQL", result["matched_skills"])
        self.assertEqual(result["missing_skills"], ["Docker"])
        self.assertEqual(
            result["matched_forms"],
            {
                "Python": "Python",
                "JavaScript": "JS",
                "Machine Learning": "ML",
                "PostgreSQL": "Postgres",
            },
        )

    def test_avoids_false_merges_for_similar_names(self):
        self.assertFalse(are_skills_equivalent("Java", "JavaScript"))
        self.assertFalse(are_skills_equivalent("C", "C++"))
        self.assertFalse(are_skills_equivalent("C", "C#"))
        self.assertFalse(are_skills_equivalent("R", "React"))

        self.assertIsNone(
            find_synonym_match_in_text(
                "Java", "Built single-page apps using JavaScript and JS"
            )
        )
        self.assertIsNone(
            find_synonym_match_in_text(
                "C", "Systems programming in C++ and C# with CSS styling"
            )
        )
        self.assertIsNone(
            find_synonym_match_in_text(
                "R", "Built React dashboards and REST APIs"
            )
        )

    def test_routes_and_template_wire_matched_forms(self):
        route_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        template_src = (REPO_ROOT / "templates" / "dashboard.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("reconcile_skills_with_matched_forms", route_src)
        self.assertIn('"matched_forms"', route_src)
        self.assertIn("matched-synonym-form", template_src)
        self.assertIn("matched: {{ matched_form }}", template_src)


if __name__ == "__main__":
    unittest.main()
