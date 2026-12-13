"""
Unit tests for lazy startup imports and caching:
- Importing document/PDF/DOCX utils does not eagerly load PyPDF2, docx, or reportlab
- lazy_import loads on first use and reuses the cached object
- PEP 562 __getattr__ resolves and caches attributes on first use
- Startup benchmark script and documentation exist
"""

import os
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.lazy_loader import lazy_import

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestLazyStartupImports(unittest.TestCase):
    def test_document_modules_do_not_eagerly_import_heavy_libs(self):
        # Run in a fresh Python process so prior imports do not skew sys.modules
        proc = subprocess.run(
            [
                sys.executable,
                os.path.join(REPO_ROOT, "scripts", "benchmark_startup.py"),
                "--runs",
                "1",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Eager heavy libraries in sys.modules at startup: none", proc.stdout)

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

    def test_startup_performance_doc_records_benchmark_numbers(self):
        doc_path = os.path.join(REPO_ROOT, "docs", "STARTUP_PERFORMANCE.md")
        self.assertTrue(os.path.exists(doc_path))
        with open(doc_path, "r", encoding="utf-8") as f:
            doc = f.read()
        self.assertIn("441.92 ms", doc)
        self.assertIn("benchmark_startup.py", doc)


if __name__ == "__main__":
    unittest.main()
