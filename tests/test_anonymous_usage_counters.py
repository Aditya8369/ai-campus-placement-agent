from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

from scripts.view_usage_counters import main as cli_main
from utils.anonymous_usage_counters import (
    ALLOWED_FEATURE_EVENTS,
    get_aggregated_counts,
    has_usage_consent,
    record_feature_usage,
    set_usage_consent,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class AnonymousUsageCountersTests(unittest.TestCase):
    def test_nothing_recorded_until_consent_given_and_withdrawing_stops_counting(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = Path(tmpdir) / "usage_counters.json"

            # Off by default
            self.assertFalse(has_usage_consent(store_path=store))
            self.assertFalse(record_feature_usage("resume_analysis", store_path=store))
            self.assertEqual(get_aggregated_counts(store_path=store), {})

            # Enable consent
            set_usage_consent(True, store_path=store)
            self.assertTrue(has_usage_consent(store_path=store))
            self.assertTrue(record_feature_usage("resume_analysis", store_path=store))
            self.assertTrue(record_feature_usage("resume_analysis", store_path=store))
            self.assertEqual(get_aggregated_counts(store_path=store), {"resume_analysis": 2})

            # Withdraw consent -> stops counting immediately
            set_usage_consent(False, store_path=store)
            self.assertFalse(has_usage_consent(store_path=store))
            self.assertFalse(record_feature_usage("resume_analysis", store_path=store))
            self.assertEqual(get_aggregated_counts(store_path=store), {"resume_analysis": 2})

    def test_no_resume_content_or_identifiers_reach_counters(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = Path(tmpdir) / "usage_counters.json"
            set_usage_consent(True, store_path=store)

            # Extra metadata is ignored
            record_feature_usage(
                "demo_mode",
                store_path=store,
                resume_text="CONFIDENTIAL_RESUME_TEXT_XYZ",
                student_name="Alex Chen",
                ip_address="203.0.113.5",
            )
            # Non-allowlisted strings (such as resume content) are rejected
            self.assertFalse(
                record_feature_usage("CONFIDENTIAL_RESUME_TEXT_XYZ", store_path=store)
            )

            raw_text = store.read_text(encoding="utf-8")
            self.assertIn("demo_mode", raw_text)
            self.assertNotIn("CONFIDENTIAL_RESUME_TEXT_XYZ", raw_text)
            self.assertNotIn("Alex Chen", raw_text)
            self.assertNotIn("203.0.113.5", raw_text)

    def test_maintainer_cli_docs_ui_and_routes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            store = Path(tmpdir) / "usage_counters.json"
            set_usage_consent(True, store_path=store)
            record_feature_usage("ats_score", store_path=store)

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = cli_main(["--path", str(store)])
            self.assertEqual(code, 0)
            self.assertIn("ats_score", buf.getvalue())

        docs = (REPO_ROOT / "docs" / "ANONYMOUS_USAGE_COUNTERS.md").read_text(encoding="utf-8")
        for event_name in ALLOWED_FEATURE_EVENTS:
            self.assertIn(event_name, docs)

        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="usageCountersConsentToggle"', index_html)
        self.assertIn("/api/usage-consent", index_html)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("/api/usage-consent", analysis_py)


if __name__ == "__main__":
    unittest.main()
