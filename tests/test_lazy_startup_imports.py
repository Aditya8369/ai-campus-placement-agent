"""
Unit tests for lazy startup imports, caching, and import-time budget enforcement (#2319):
- Importing startup/document/AI/link/audit modules does not eagerly load heavy libraries
- Startup import time stays within the documented budget and fails when budget is exceeded
- lazy_import loads on first use and reuses the cached object
- PEP 562 __getattr__ resolves and caches attributes on first use
- Existing behavior and mock patch targets remain intact
"""

import json
import os
import subprocess
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.benchmark_startup import DEFAULT_STARTUP_IMPORT_BUDGET_MS
from utils.lazy_loader import lazy_import

BENCHMARK_SCRIPT = os.path.join(REPO_ROOT, "scripts", "benchmark_startup.py")


class TestLazyStartupImports(unittest.TestCase):
    def test_document_modules_do_not_eagerly_import_heavy_libs(self):
        # Run in a fresh Python process so prior imports do not skew sys.modules
        proc = subprocess.run(
            [
                sys.executable,
                BENCHMARK_SCRIPT,
                "--runs",
                "1",
                "--budget-ms",
                str(DEFAULT_STARTUP_IMPORT_BUDGET_MS),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("Eager heavy libraries in sys.modules at startup: none", proc.stdout)

    def test_startup_import_time_passes_documented_budget_and_fails_when_exceeded(self):
        proc_ok = subprocess.run(
            [
                sys.executable,
                BENCHMARK_SCRIPT,
                "--runs",
                "2",
                "--budget-ms",
                str(DEFAULT_STARTUP_IMPORT_BUDGET_MS),
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr or proc_ok.stdout)
        payload = json.loads(proc_ok.stdout)
        self.assertTrue(payload["passed"], payload)
        self.assertEqual(payload["eager_heavy_libraries"], [])
        self.assertLessEqual(payload["median_ms"], DEFAULT_STARTUP_IMPORT_BUDGET_MS)

        # Verify enforcement fails deterministically when the import time exceeds the budget
        proc_over = subprocess.run(
            [
                sys.executable,
                BENCHMARK_SCRIPT,
                "--runs",
                "1",
                "--budget-ms",
                "0.01",
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(proc_over.returncode, 0)
        over_payload = json.loads(proc_over.stdout)
        self.assertFalse(over_payload["within_budget"])
        self.assertFalse(over_payload["passed"])

    def test_lazy_import_loads_once_and_reuses_cached_object(self):
        lazy_import.cache_clear()
        fake_mod = types.ModuleType("fake_heavy_lib")
        fake_cls = type("FakeHeavyObj", (), {})
        fake_mod.FakeHeavyObj = fake_cls

        with patch.dict(sys.modules, {"fake_heavy_lib": fake_mod}):
            first = lazy_import("fake_heavy_lib", "FakeHeavyObj")
            second = lazy_import("fake_heavy_lib", "FakeHeavyObj")
            self.assertIs(first, fake_cls)
            self.assertIs(first, second)
        lazy_import.cache_clear()

    def test_pep562_getattr_resolves_and_caches_on_first_use(self):
        import utils.resume_builder as rb

        fake_docx = types.ModuleType("docx")
        fake_doc = type("FakeDocument", (), {})
        fake_docx.Document = fake_doc

        lazy_import.cache_clear()
        with patch.dict(sys.modules, {"docx": fake_docx}):
            resolved_1 = rb.__getattr__("Document")
            resolved_2 = rb.Document
            self.assertIs(resolved_1, fake_doc)
            self.assertIs(resolved_2, fake_doc)
        rb.__dict__.pop("Document", None)
        lazy_import.cache_clear()

    def test_lazy_helpers_preserve_feature_behavior_and_patch_targets(self):
        from agents.github_agent import GitHubAnalyzerAgent
        from utils.accessibility_audit import audit_html_accessibility
        from utils.lighthouse_ci import compute_heuristic_scores
        from utils.pdf_link_inspector import audit_pdf_resume_links
        from utils.pdf_metadata_service import read_pdf_metadata
        import utils.pdf_reader as pdf_reader
        import utils.job_url_extractor as job_url_extractor

        # 1. pdf_reader allows patching PdfReader without importing PyPDF2
        mock_reader = MagicMock()
        mock_reader.is_encrypted = False
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "A" * 150
        mock_reader.pages = [mock_page]
        with patch("utils.pdf_reader.PdfReader", return_value=mock_reader):
            extracted = pdf_reader.extract_text_from_pdf_bytes(b"%PDF-1.4\n%%EOF")
        self.assertGreaterEqual(len(extracted), 150)

        # 2. Metadata & link inspection fallbacks still operate cleanly
        sample_pdf = b"%PDF-1.4\n1 0 obj << /Author (Test User) >> endobj\n%%EOF"
        meta = read_pdf_metadata(sample_pdf)
        self.assertEqual(meta.get("author"), "Test User")
        link_audit = audit_pdf_resume_links(b"", extracted_text="GitHub: https://github.com/octocat")
        self.assertTrue(link_audit.get("has_unlinked_urls"))
        self.assertEqual(link_audit.get("network_calls_made"), 0)

        # 3. GitHub & URL extractor pure methods work with lazy imports and PEP 562 attributes
        self.assertEqual(GitHubAnalyzerAgent.extract_username("https://github.com/octocat"), "octocat")
        self.assertTrue(hasattr(job_url_extractor, "_PinnedAddressAdapter"))

        # 4. Accessibility & Lighthouse heuristics still evaluate HTML
        a11y_violations = audit_html_accessibility(
            "<!DOCTYPE html><html lang='en'><head><title>Test</title></head><body><h1>Hi</h1></body></html>"
        )
        self.assertEqual(a11y_violations, [])
        perf, a11y, bp, _ = compute_heuristic_scores(
            "<!DOCTYPE html><html lang='en'><head><title>Test</title></head><body><h1>Hi</h1></body></html>",
            200,
            {},
            15.0,
        )
        self.assertGreater(a11y, 0.5)
        self.assertGreater(perf, 0.5)
        self.assertGreater(bp, 0.5)

    def test_startup_performance_doc_records_benchmark_numbers(self):
        doc_path = os.path.join(REPO_ROOT, "docs", "STARTUP_PERFORMANCE.md")
        self.assertTrue(os.path.exists(doc_path))
        with open(doc_path, "r", encoding="utf-8") as f:
            doc = f.read()
        self.assertIn("441.92 ms", doc)
        self.assertIn("benchmark_startup.py", doc)
        self.assertIn("250.0 ms", doc)


if __name__ == "__main__":
    unittest.main()
