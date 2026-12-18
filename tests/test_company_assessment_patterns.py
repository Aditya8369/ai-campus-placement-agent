"""
Tests for Company Online Assessment Pattern Profiles (#1216).
Covers:
- JSON Schema and validator checks on real data/companies.json
- Rejection of malformed assessment entries (empty sections, invalid dates/URLs, invalid types)
- Clear preservation of unknown (`None`) values without guessing
- UI rendering on company page (`templates/companies.html`) showing pattern table + verification metadata
  for companies with data and "not available" + correction link for companies without data
- Optional Flask integration checks when Flask is available
"""

import json
import sys
import types
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Minimal dotenv stub when running outside full virtualenv
if "dotenv" not in sys.modules:
    _dotenv = types.ModuleType("dotenv")
    _dotenv.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv

# Stub pytest if running under stdlib unittest without pytest installed
if "pytest" not in sys.modules:
    sys.modules["pytest"] = types.ModuleType("pytest")

try:
    import flask  # noqa: F401
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False

from tests.test_companies_schema import (
    test_current_companies_json_file_passes_schema_validation,
    test_schema_accepts_assessment_with_unknown_nulls,
    test_schema_file_exists_and_is_valid_json,
    test_validation_rejects_malformed_assessment_entries,
)
from utils.company_schema_validator import (
    load_company_assessment_lookup,
    normalize_assessment_pattern,
    validate_companies_data,
)


class TestCompanyAssessmentSchemaAndData(unittest.TestCase):
    def test_real_companies_json_and_schema_pass(self):
        test_schema_file_exists_and_is_valid_json()
        test_current_companies_json_file_passes_schema_validation()
        test_schema_accepts_assessment_with_unknown_nulls()
        test_validation_rejects_malformed_assessment_entries()

    def test_companies_json_carries_source_and_verification_dates(self):
        with open(PROJECT_ROOT / "data" / "companies.json", "r", encoding="utf-8") as fh:
            data = json.load(fh)

        with_assessment = [name for name, prof in data.items() if "assessment" in prof]
        without_assessment = [name for name, prof in data.items() if "assessment" not in prof]

        # Must cover both companies with assessment patterns and companies without them
        self.assertGreaterEqual(len(with_assessment), 5)
        self.assertGreaterEqual(len(without_assessment), 5)

        for comp_name in with_assessment:
            assess = data[comp_name]["assessment"]
            self.assertTrue(assess["last_verified"])
            self.assertTrue(assess["source_url"].startswith(("http://", "https://")))
            self.assertGreaterEqual(len(assess["sections"]), 1)

    def test_lookup_and_normalization_preserve_unknowns(self):
        lookup = load_company_assessment_lookup(PROJECT_ROOT / "data" / "companies.json")
        self.assertIn("amazon", lookup)
        self.assertIn("tcs", lookup)
        self.assertNotIn("adobe", lookup)

        amazon = lookup["amazon"]
        # Work Style Simulation question count is explicitly null/unknown
        work_style = [s for s in amazon["sections"] if "Work Style" in s["name"]][0]
        self.assertIsNone(work_style["question_count"])
        self.assertIsNone(work_style["sectional_cutoff"])

        self.assertIsNone(normalize_assessment_pattern({"sections": []}) )
        # Missing assessment key should normalize to None when passed to normalize_assessment_pattern
        self.assertIsNone(normalize_assessment_pattern(None))

    def test_schema_rejects_non_dict_assessment(self):
        invalid = {
            "TestCorp": {
                "overview": "Software company",
                "hiring_process": "Assessment then interview",
                "technical_rounds": "Coding",
                "hr_rounds": "Behavioral",
                "frequent_topics": ["DSA"],
                "required_skills": ["Python"],
                "prep_tips": "Practice",
                "eligibility": "60%",
                "last_updated": "2026-10-20",
                "source": "TestCorp (https://testcorp.example.com)",
                "source_name": "TestCorp",
                "source_url": "https://testcorp.example.com",
                "assessment": "not-an-object",
            }
        }
        errors = validate_companies_data(invalid)
        self.assertTrue(any(e.field == "assessment" for e in errors))


class TestCompanyAssessmentTemplateRendering(unittest.TestCase):
    def test_companies_template_renders_pattern_table_and_not_available_state(self):
        lookup = load_company_assessment_lookup(PROJECT_ROOT / "data" / "companies.json")

        companies_for_view = [
            {
                "id": "comp_amazon",
                "company_name": "Amazon",
                "industry": "Cloud & E-Commerce",
                "hiring_tier": "Tier 1",
                "overview": "Cloud and e-commerce engineering.",
                "headquarters": "Seattle / India",
                "typical_ctc_range": "20-45 LPA",
                "hiring_workflow": ["Online Assessment", "Technical Interviews"],
                "primary_tech_stack": ["Java", "Python"],
                "is_followed": False,
                "eligibility": {"eligible": True, "status": "Eligible"},
                "frequently_asked_questions": [],
                "assessment": lookup["amazon"],
                "enriched": {
                    "source_name": "Amazon Jobs",
                    "source_url": "https://amazon.jobs/en/business_categories/student-programs",
                    "last_updated": "2026-10-25",
                    "is_verified": True,
                    "freshness_badge": "success",
                    "freshness_label": "Current 2026 Season",
                    "assessment": lookup["amazon"],
                },
            },
            {
                "id": "comp_zoho",
                "company_name": "Zoho",
                "industry": "SaaS",
                "hiring_tier": "Startup",
                "overview": "Product engineering company.",
                "headquarters": "Chennai",
                "typical_ctc_range": "8-14 LPA",
                "hiring_workflow": ["Aptitude", "Coding"],
                "primary_tech_stack": ["C", "Java"],
                "is_followed": False,
                "eligibility": {"eligible": True, "status": "Eligible"},
                "frequently_asked_questions": [],
                "assessment": None,
                "enriched": {
                    "source_name": "Zoho Careers",
                    "source_url": "https://www.zoho.com/careers/",
                    "last_updated": "2026-10-08",
                    "is_verified": True,
                    "freshness_badge": "success",
                    "freshness_label": "Current 2026 Season",
                    "assessment": None,
                },
            },
        ]

        env = Environment(loader=FileSystemLoader(str(PROJECT_ROOT / "templates")))
        env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}/{kw.get('filename', '')}"
        env.globals["request"] = types.SimpleNamespace(path="/companies")
        env.globals["csrf_token"] = lambda: "test-csrf"
        env.filters["safe_url"] = lambda url: url if str(url or "").startswith(("http://", "https://")) else "#"

        tpl = env.get_template("companies.html")
        html = tpl.render(
            companies=companies_for_view,
            total_count=2,
            search_query="",
            tier_filter="",
            industry_filter="",
            tech_filter="",
            process_query="",
            eligible_only=False,
            student_profile={},
            available_tiers=["Tier 1", "Startup"],
            available_industries=["Cloud & E-Commerce", "SaaS"],
            available_techs=["Java", "Python", "C"],
        )

        soup = BeautifulSoup(html, "html.parser")
        boxes = soup.select("[data-assessment-pattern-box]")
        self.assertEqual(len(boxes), 2)

        # First modal (Amazon): shows pattern table, explicit "Unknown", last verified date, source & correction link
        amazon_text = boxes[0].get_text(" ", strip=True)
        self.assertIn("Online Coding Challenge", amazon_text)
        self.assertIn("Work Style Simulation", amazon_text)
        self.assertIn("70 min", amazon_text)
        self.assertIn("Unknown", amazon_text)
        self.assertIn("Last verified: 2026-10-25", amazon_text)
        self.assertIn("Submit corrections", amazon_text)
        amazon_links = [a.get("href", "") for a in boxes[0].find_all("a")]
        self.assertTrue(any("amazon.jobs" in h for h in amazon_links))
        self.assertTrue(any("/companies/suggest?type=update&company_id=comp_amazon" in h for h in amazon_links))

        # Second modal (Zoho): shows "Not available" / "not available" cleanly + correction link
        zoho_text = boxes[1].get_text(" ", strip=True)
        self.assertIn("not available", zoho_text.lower())
        zoho_links = [a.get("href", "") for a in boxes[1].find_all("a")]
        self.assertTrue(any("/companies/suggest?type=update&company_id=comp_zoho" in h for h in zoho_links))


@unittest.skipUnless(HAS_FLASK, "Flask not installed in offline test environment")
class TestCompanyAssessmentRoutes(unittest.TestCase):
    def setUp(self):
        from app import create_app

        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()

    def test_api_company_returns_assessment_when_present_or_none(self):
        resp_amazon = self.client.get("/api/company/Amazon")
        self.assertEqual(resp_amazon.status_code, 200)
        data_amazon = resp_amazon.get_json()
        self.assertIsInstance(data_amazon["details"]["assessment"], dict)
        self.assertEqual(data_amazon["details"]["assessment"]["last_verified"], "2026-10-25")

        resp_adobe = self.client.get("/api/company/Adobe")
        self.assertEqual(resp_adobe.status_code, 200)
        data_adobe = resp_adobe.get_json()
        self.assertIsNone(data_adobe["details"]["assessment"])


if __name__ == "__main__":
    unittest.main()
