"""
Unit tests for optional local OCR support on scanned PDFs:
- Disabled by default (OCR never runs unless ENABLE_OCR_FALLBACK=True)
- Scanned sample produces editable text, is_ocr_based=True, and quality warning
- File size, page count, and timeout limits stop oversized/slow files
- Route and template wiring (/api/ocr/extract, editable review UI, dashboard banner)
"""

import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

if "PyPDF2" not in sys.modules:
    _pypdf2_stub = types.ModuleType("PyPDF2")
    _pypdf2_stub.PdfReader = object
    _pypdf2_errors = types.ModuleType("PyPDF2.errors")
    _pypdf2_errors.PdfReadError = Exception
    _pypdf2_stub.errors = _pypdf2_errors
    sys.modules["PyPDF2"] = _pypdf2_stub
    sys.modules["PyPDF2.errors"] = _pypdf2_errors

if "docx" not in sys.modules:
    _docx_stub = types.ModuleType("docx")
    _docx_stub.Document = object
    sys.modules["docx"] = _docx_stub

import config
from utils import pdf_reader

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _FakePage:
    def __init__(self, text=""):
        self._text = text

    def extract_text(self):
        return self._text


class _FakeReader:
    def __init__(self, _path):
        self.pages = [_FakePage("")]


class TestOptionalOcr(unittest.TestCase):
    def test_ocr_is_disabled_by_default_and_never_runs_unless_enabled(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4\n%%EOF\n")
            pdf_path = tmp.name

        try:
            with patch.object(config, "ENABLE_OCR_FALLBACK", False), \
                 patch.object(pdf_reader, "PdfReader", _FakeReader), \
                 patch.object(pdf_reader, "extract_text_with_ocr_fallback") as mock_ocr:
                res = pdf_reader.extract_pdf_with_ocr_metadata(pdf_path, run_ocr=True)
                mock_ocr.assert_not_called()
                self.assertTrue(res["is_scanned"])
                self.assertFalse(res["ocr_enabled"])
                self.assertFalse(res["is_ocr_based"])
                self.assertEqual(res["text"], "")
        finally:
            os.remove(pdf_path)

    def test_scanned_sample_produces_editable_text_and_quality_warning_when_enabled(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4\n%%EOF\n")
            pdf_path = tmp.name

        fake_pytesseract = types.SimpleNamespace(
            image_to_string=lambda img: "Alex Verma\nPython Flask SQL Developer\nBuilt REST API reducing latency by 40%."
        )
        fake_pdf2image = types.SimpleNamespace(
            convert_from_path=lambda path, first_page=1, last_page=5: ["page1_img"]
        )

        try:
            with patch.object(config, "ENABLE_OCR_FALLBACK", True), \
                 patch.object(pdf_reader, "PdfReader", _FakeReader), \
                 patch.dict(sys.modules, {"pytesseract": fake_pytesseract, "pdf2image": fake_pdf2image}):
                res = pdf_reader.extract_pdf_with_ocr_metadata(pdf_path, run_ocr=True)
                self.assertTrue(res["is_scanned"])
                self.assertTrue(res["ocr_enabled"])
                self.assertTrue(res["is_ocr_based"])
                self.assertIn("Alex Verma", res["text"])
                self.assertIn("OCR", res["ocr_quality_warning"])
        finally:
            os.remove(pdf_path)

    def test_large_files_page_count_and_timeout_are_stopped_by_limits(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"x" * 2048)
            pdf_path = tmp.name

        try:
            # 1. File size limit
            with patch.object(config, "ENABLE_OCR_FALLBACK", True), \
                 patch.object(config, "OCR_MAX_FILE_BYTES", 1024):
                with self.assertRaises(ValueError) as ctx:
                    pdf_reader.extract_text_with_ocr_fallback(pdf_path)
                self.assertIn("exceeds OCR limit", str(ctx.exception))

            # 2. Page count limit
            fake_pdf2image_many = types.SimpleNamespace(
                convert_from_path=lambda path, first_page=1, last_page=5: ["p1", "p2", "p3"]
            )
            fake_pytesseract = types.SimpleNamespace(image_to_string=lambda img: "text")
            with patch.object(config, "ENABLE_OCR_FALLBACK", True), \
                 patch.object(config, "OCR_MAX_FILE_BYTES", 10 * 1024 * 1024), \
                 patch.object(config, "OCR_MAX_PAGES", 2), \
                 patch.dict(sys.modules, {"pytesseract": fake_pytesseract, "pdf2image": fake_pdf2image_many}):
                with self.assertRaises(ValueError) as ctx2:
                    pdf_reader.extract_text_with_ocr_fallback(pdf_path)
                self.assertIn("page limit", str(ctx2.exception))

            # 3. Time limit
            fake_pdf2image_one = types.SimpleNamespace(
                convert_from_path=lambda path, first_page=1, last_page=5: ["p1"]
            )
            with patch.object(config, "ENABLE_OCR_FALLBACK", True), \
                 patch.object(config, "OCR_MAX_FILE_BYTES", 10 * 1024 * 1024), \
                 patch.object(config, "OCR_MAX_PAGES", 5), \
                 patch.object(config, "OCR_TIMEOUT_SECONDS", 0.0), \
                 patch.dict(sys.modules, {"pytesseract": fake_pytesseract, "pdf2image": fake_pdf2image_one}), \
                 patch("time.monotonic", side_effect=[0.0, 5.0]):
                with self.assertRaises(TimeoutError) as ctx3:
                    pdf_reader.extract_text_with_ocr_fallback(pdf_path)
                self.assertIn("time limit", str(ctx3.exception))
        finally:
            os.remove(pdf_path)

    def test_routes_and_templates_wired(self):
        with open(os.path.join(REPO_ROOT, "routes", "analysis.py"), "r", encoding="utf-8") as f:
            analysis_src = f.read()
        self.assertIn("/api/ocr/extract", analysis_src)
        self.assertIn("is_ocr_based", analysis_src)

        with open(os.path.join(REPO_ROOT, "templates", "index.html"), "r", encoding="utf-8") as f:
            idx_html = f.read()
        for token in ("scannedPdfOcrBanner", "btnRunLocalOcr", "ocrRecognizedTextEditor", "isOcrBasedInput"):
            self.assertIn(token, idx_html)

        with open(os.path.join(REPO_ROOT, "templates", "dashboard.html"), "r", encoding="utf-8") as f:
            dash_html = f.read()
        self.assertIn("ocrQualityWarningBanner", dash_html)


if __name__ == "__main__":
    unittest.main()
