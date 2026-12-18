"""
Verification tests for the synthetic resume fixture corpus and shared loader (#1991).
"""

from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow standalone execution in stdlib-only environments without python-dotenv.
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from tests.resume_fixtures import (  # noqa: E402
    RESUMES_FIXTURES_DIR,
    RESUMES_README_PATH,
    SYNTHETIC_RESUME_FIXTURES,
    audit_fixture_privacy,
    list_resume_fixtures,
    load_all_resume_fixtures,
    load_resume_fixture,
)
from utils.resume_section_completeness import evaluate_section_completeness  # noqa: E402
from utils.resume_section_parser import parse_resume_sections  # noqa: E402
from utils.resume_section_validator import ResumeSectionValidator  # noqa: E402


class TestSyntheticResumeFixtures1991(unittest.TestCase):
    """Acceptance tests for Issue #1991 synthetic resume corpus."""

    def test_at_least_eight_synthetic_resumes_covering_required_styles(self) -> None:
        self.assertTrue(RESUMES_FIXTURES_DIR.is_dir())
        self.assertGreaterEqual(len(SYNTHETIC_RESUME_FIXTURES), 8)
        categories = set(SYNTHETIC_RESUME_FIXTURES.values())
        for required in (
            "fresher",
            "experienced",
            "non_it",
            "short",
            "long",
            "many_projects",
            "missing_sections",
        ):
            self.assertIn(required, categories, f"Missing synthetic profile category '{required}'")

        for filename in SYNTHETIC_RESUME_FIXTURES:
            text = load_resume_fixture(filename)
            self.assertTrue(text.strip(), f"Fixture {filename} must not be empty")

        all_fixtures = load_all_resume_fixtures()
        self.assertGreaterEqual(len(all_fixtures), 12)
        self.assertEqual(set(all_fixtures.keys()), set(list_resume_fixtures()))

    def test_readme_documents_fabrication_policy_and_how_to_add_fixtures(self) -> None:
        self.assertTrue(RESUMES_README_PATH.is_file(), "Missing tests/fixtures/resumes/README.md")
        readme = RESUMES_README_PATH.read_text(encoding="utf-8")
        self.assertIn("fabricated", readme.lower())
        self.assertIn("How to Add More Fixtures", readme)
        self.assertIn("load_resume_fixture", readme)
        for filename in SYNTHETIC_RESUME_FIXTURES:
            self.assertIn(filename, readme, f"README missing documentation for {filename}")

    def test_all_fixtures_contain_no_real_emails_or_phone_numbers(self) -> None:
        all_fixtures = load_all_resume_fixtures()
        for filename, text in all_fixtures.items():
            violations = audit_fixture_privacy(text, filename=filename)
            self.assertEqual(violations, [], f"Privacy violation in {filename}: {violations}")

    def test_section_parser_validator_and_completeness_on_synthetic_profiles(self) -> None:
        validator = ResumeSectionValidator()

        short_text = load_resume_fixture("short_resume.txt")
        long_text = load_resume_fixture("long_resume.txt")
        self.assertGreater(len(long_text.split()), len(short_text.split()) * 4)

        missing_text = load_resume_fixture("missing_sections_resume.txt")
        missing_val = validator.validate_sections(missing_text)
        self.assertIn("skills", missing_val["missing_sections"])
        self.assertIn("experience", missing_val["missing_sections"])
        self.assertIn("projects", missing_val["missing_sections"])

        missing_comp = evaluate_section_completeness(missing_text)
        self.assertLess(missing_comp["completeness_score"], 50)

        experienced_text = load_resume_fixture("experienced_resume.txt")
        exp_parsed = parse_resume_sections(experienced_text)
        exp_sections = exp_parsed["sections"]
        self.assertTrue(exp_sections["skills"].strip())
        self.assertTrue(exp_sections["experience"].strip())
        self.assertTrue(exp_sections["education"].strip())

        non_it_parsed = parse_resume_sections(load_resume_fixture("non_it_resume.txt"))
        non_it_sections = non_it_parsed["sections"]
        self.assertTrue(non_it_sections["skills"].strip())
        self.assertTrue(non_it_sections["experience"].strip())

        many_projects_text = load_resume_fixture("many_projects_resume.txt")
        many_proj_sections = parse_resume_sections(many_projects_text)["sections"]
        self.assertGreater(len(many_proj_sections["projects"].splitlines()), 10)

        missing_parsed = parse_resume_sections(missing_text)
        self.assertGreaterEqual(len(missing_parsed["warnings"]), 2)


if __name__ == "__main__":
    unittest.main()
