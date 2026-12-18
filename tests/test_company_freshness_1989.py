"""Tests for company profile freshness metadata and stale notice (#1989)."""

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Allow running under minimal Python environments that lack python-dotenv or Flask
try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

try:
    import flask as _flask  # noqa: F401
except ImportError:
    flask_stub = types.ModuleType("flask")
    flask_stub.request = types.SimpleNamespace(remote_addr="127.0.0.1", path="/")
    flask_stub.jsonify = lambda *a, **kw: (a, kw)
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: "/"
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = flask_stub

try:
    import flask_limiter as _fl  # noqa: F401
except ImportError:
    fl_stub = types.ModuleType("flask_limiter")

    class _DummyLimiter:
        def __init__(self, *a, **kw):
            pass

        def limit(self, *a, **kw):
            return lambda fn: fn

        def exempt(self, fn):
            return fn

        def init_app(self, app):
            pass

    fl_stub.Limiter = _DummyLimiter
    sys.modules["flask_limiter"] = fl_stub
    fl_util_stub = types.ModuleType("flask_limiter.util")
    fl_util_stub.get_remote_address = lambda: "127.0.0.1"
    sys.modules["flask_limiter.util"] = fl_util_stub

import config  # noqa: E402
from utils import database as db_utils  # noqa: E402
from utils.company_data_validator import validate_company_file  # noqa: E402
from utils.company_interview_prep_service import validate_company_prep_entry  # noqa: E402
from utils.company_profile_manager import (  # noqa: E402
    enrich_company_hiring_guide,
    ensure_company_profiles_table,
    get_company_stale_months,
    is_hiring_guide_outdated,
    list_company_profiles,
    seed_default_company_profiles,
)
from utils.company_schema_validator import SCHEMA_PATH, validate_companies_data  # noqa: E402


def _valid_hiring_guide_entry() -> dict:
    return {
        "overview": "ExampleCorp builds scalable distributed systems and developer tooling.",
        "hiring_process": "Online Assessment -> Technical Round 1 -> Technical Round 2 -> HR Round",
        "technical_rounds": "Covers Data Structures, Algorithms, SQL, and System Design.",
        "hr_rounds": "Evaluates communication, ownership, and collaboration.",
        "frequent_topics": ["Arrays", "Trees", "SQL"],
        "required_skills": ["Python", "SQL"],
        "prep_tips": "Practice medium coding problems and explain complexity trade-offs.",
        "eligibility": "Minimum 6.5 CGPA with no active backlogs.",
        "last_updated": "2026-10-18",
        "source": "ExampleCorp Careers Portal (https://careers.examplecorp.com)",
        "source_name": "ExampleCorp Careers Portal",
        "source_url": "https://careers.examplecorp.com",
    }


class TestCompanyFreshnessMetadata1989(unittest.TestCase):
    def test_all_backfilled_data_files_have_last_updated_and_source(self):
        companies_data = json.loads((PROJECT_ROOT / "data" / "companies.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(companies_data), 15)
        for name, entry in companies_data.items():
            self.assertTrue(
                isinstance(entry.get("last_updated"), str) and entry["last_updated"].strip(),
                f"data/companies.json[{name}] missing last_updated",
            )
            self.assertTrue(
                isinstance(entry.get("source"), str) and entry["source"].strip(),
                f"data/companies.json[{name}] missing source",
            )

        prep_data = json.loads(
            (PROJECT_ROOT / "data" / "company_interview_prep.json").read_text(encoding="utf-8")
        )
        for name, entry in prep_data.items():
            self.assertTrue(
                isinstance(entry.get("last_updated"), str) and entry["last_updated"].strip(),
                f"data/company_interview_prep.json[{name}] missing last_updated",
            )
            self.assertTrue(
                isinstance(entry.get("source"), str) and entry["source"].strip(),
                f"data/company_interview_prep.json[{name}] missing source",
            )
            ok, errs = validate_company_prep_entry(entry)
            self.assertTrue(ok, f"Prep entry {name} invalid: {errs}")

        tpl = json.loads(
            (PROJECT_ROOT / "data" / "company_contribution_template.json").read_text(encoding="utf-8")
        )
            # Contribution template must demonstrate both fields
        self.assertTrue(isinstance(tpl.get("last_updated"), str) and tpl["last_updated"].strip())
        self.assertTrue(isinstance(tpl.get("source"), str) and tpl["source"].strip())
        ok, errs = validate_company_prep_entry(tpl)
        self.assertTrue(ok, f"Contribution template invalid: {errs}")

    def test_schema_and_validators_fail_when_missing_last_updated_or_source(self):
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        req_fields = schema["definitions"]["CompanyProfile"]["required"]
        self.assertIn("last_updated", req_fields)
        self.assertIn("source", req_fields)
        self.assertIn("source", schema["definitions"]["CompanyProfile"]["properties"])

        for missing_field in ("last_updated", "source"):
            broken = _valid_hiring_guide_entry()
            broken.pop(missing_field)
            schema_errors = validate_companies_data({"BrokenCorp": broken})
            self.assertTrue(
                any(e.field == missing_field for e in schema_errors),
                f"Expected validate_companies_data to fail on missing {missing_field}",
            )

            with tempfile.TemporaryDirectory() as tmp_dir:
                temp_json = Path(tmp_dir) / "companies_missing.json"
                temp_json.write_text(json.dumps({"BrokenCorp": broken}), encoding="utf-8")

                file_res = validate_company_file(temp_json)
                self.assertFalse(file_res.is_valid)
                self.assertTrue(any(e.field == missing_field for e in file_res.errors))

                proc = subprocess.run(
                    [sys.executable, "scripts/validate_company_data.py", str(temp_json), "--strict", "--quiet"],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 1)

        # Also ensure interview prep entry validation rejects missing source
        bad_prep = {
            "company_name": "Acme",
            "typical_rounds": ["OA", "Technical"],
            "commonly_tested_topics": ["DSA"],
            "preparation_tips": ["Practice medium problems"],
            "last_updated": "2026-10-15",
        }
        ok, errs = validate_company_prep_entry(bad_prep)
        self.assertFalse(ok)
        self.assertTrue(any("source" in e for e in errs))

    def test_configurable_stale_months_threshold_and_notice(self):
        self.assertGreaterEqual(config.COMPANY_DATA_STALE_MONTHS, 1)
        self.assertEqual(config.COMPANY_DATA_STALE_MONTHS, config.Config.COMPANY_DATA_STALE_MONTHS)

        five_months_ago = (datetime.now(timezone.utc) - timedelta(days=150)).strftime("%Y-%m-%d")
        sample = {
            "last_updated": five_months_ago,
            "source": "FreshCorp Careers (https://freshcorp.example.com)",
            "source_name": "FreshCorp Careers",
            "source_url": "https://freshcorp.example.com",
            "verification_status": "verified",
            "is_verified": True,
        }

        # With default/12 months threshold, 5 months old is fresh
        with patch.dict(os.environ, {"COMPANY_DATA_STALE_MONTHS": "12"}):
            self.assertEqual(get_company_stale_months(), 12)
            self.assertFalse(is_hiring_guide_outdated(five_months_ago))
            fresh_enriched = enrich_company_hiring_guide("FreshCorp", sample)
            self.assertFalse(fresh_enriched["is_outdated"])
            self.assertIsNone(fresh_enriched["outdated_warning"])
            self.assertEqual(fresh_enriched["source"], "FreshCorp Careers (https://freshcorp.example.com)")

        # With 3 months threshold, 5 months old is stale and triggers notice
        with patch.dict(os.environ, {"COMPANY_DATA_STALE_MONTHS": "3"}):
            self.assertEqual(get_company_stale_months(), 3)
            self.assertTrue(is_hiring_guide_outdated(five_months_ago))
            stale_enriched = enrich_company_hiring_guide("FreshCorp", sample)
            self.assertTrue(stale_enriched["is_outdated"])
            self.assertIsNotNone(stale_enriched["outdated_warning"])
            self.assertIn("over 3 months ago", stale_enriched["outdated_warning"])
            self.assertEqual(stale_enriched["stale_threshold_months"], 3)

    def test_seed_default_company_profiles_backfills_last_updated_and_source(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_db = Path(tmp_dir) / "test_companies.db"
            with patch.object(config, "DATABASE_PATH", temp_db):
                with db_utils.get_db_connection() as conn:
                    ensure_company_profiles_table(conn)
                    # Simulate a legacy Google row missing last_updated & source
                    conn.execute(
                        """
                        INSERT INTO company_profiles (id, company_name, industry, is_active)
                        VALUES ('legacy-google', 'Google', 'Technology', 1)
                        """
                    )
                    conn.commit()

                seed_default_company_profiles()
                profiles = list_company_profiles(active_only=True)
                self.assertGreaterEqual(len(profiles), 15)
                for p in profiles:
                    self.assertTrue(
                        isinstance(p.get("last_updated"), str) and p["last_updated"].strip(),
                        f"Seeded DB row {p.get('company_name')} missing last_updated",
                    )
                    self.assertTrue(
                        isinstance(p.get("source"), str) and p["source"].strip(),
                        f"Seeded DB row {p.get('company_name')} missing source",
                    )

    def test_companies_template_displays_source_last_updated_and_stale_notice(self):
        template_path = PROJECT_ROOT / "templates" / "companies.html"
        html = template_path.read_text(encoding="utf-8")
        self.assertIn("data-company-freshness-summary", html)
        self.assertIn("data-company-freshness-panel", html)
        self.assertIn("data-stale-notice", html)
        self.assertIn("company.enriched.outdated_warning", html)
        self.assertIn("company.enriched.last_updated_display", html)
        self.assertIn("company.enriched.source", html)


if __name__ == "__main__":
    unittest.main()
