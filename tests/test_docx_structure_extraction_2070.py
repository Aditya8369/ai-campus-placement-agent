import importlib.machinery
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

try:
    import PyPDF2  # noqa: F401
    import PyPDF2.errors  # noqa: F401
except ImportError:
    _fake_pypdf2 = types.ModuleType("PyPDF2")
    _fake_pypdf2.__path__ = []
    _fake_pypdf2.__spec__ = importlib.machinery.ModuleSpec("PyPDF2", None, is_package=True)

    class _DummyPdfReader:
        def __init__(self, *args, **kwargs):
            self.pages = []
            self.is_encrypted = False

    _fake_pypdf2_errors = types.ModuleType("PyPDF2.errors")
    _fake_pypdf2_errors.__spec__ = importlib.machinery.ModuleSpec("PyPDF2.errors", None)

    class PdfReadError(Exception):
        pass

    _fake_pypdf2_errors.PdfReadError = PdfReadError
    _fake_pypdf2.PdfReader = _DummyPdfReader
    _fake_pypdf2.errors = _fake_pypdf2_errors
    sys.modules["PyPDF2"] = _fake_pypdf2
    sys.modules["PyPDF2.errors"] = _fake_pypdf2_errors

from utils import pdf_reader
from utils.docx_structure_extractor import extract_docx_structured_lines
from utils.pdf_reader import extract_text_from_docx, extract_text_from_docx_bytes
from utils.upload_security_sandbox import extract_docx_text_safe

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "resumes"
PLAIN_DOCX = FIXTURES_DIR / "plain_paragraphs_sample.docx"
NESTED_MERGED_DOCX = FIXTURES_DIR / "nested_merged_tables_sample.docx"
HDR_FTR_TEXTBOX_DOCX = FIXTURES_DIR / "headers_footers_textbox_sample.docx"


def _make_stub_docx_module():
    class _DummyDoc:
        def __init__(self, _src):
            self.paragraphs = []
            self.tables = []
            self.sections = []

    stub = types.SimpleNamespace(Document=_DummyDoc)
    return stub


class TestDocxStructureExtraction2070(unittest.TestCase):
    def test_plain_docx_produces_identical_paragraph_text(self):
        self.assertTrue(PLAIN_DOCX.exists())
        expected_plain = "\n".join(
            [
                "Kiran Rao",
                "kiran.rao@example.com | +1-555-0133",
                "SUMMARY",
                "Backend engineering graduate specializing in Python, FastAPI, and PostgreSQL databases.",
                "EDUCATION",
                "B.Tech Computer Science, National Institute of Computing (2022 - 2026)",
            ]
        )

        lines = extract_docx_structured_lines(PLAIN_DOCX)
        self.assertEqual("\n".join(lines), expected_plain)

        raw_bytes = PLAIN_DOCX.read_bytes()
        self.assertEqual(extract_docx_text_safe(raw_bytes), expected_plain)
        self.assertEqual(extract_text_from_docx_bytes(raw_bytes), expected_plain)

        if pdf_reader.docx is None:
            with patch.object(pdf_reader, "docx", _make_stub_docx_module()):
                via_docx_fn = extract_text_from_docx(str(PLAIN_DOCX))
        else:
            via_docx_fn = extract_text_from_docx(str(PLAIN_DOCX))
        self.assertEqual(via_docx_fn, expected_plain)

    def test_nested_and_merged_tables_extracted_in_order_without_duplicates(self):
        self.assertTrue(NESTED_MERGED_DOCX.exists())
        raw_bytes = NESTED_MERGED_DOCX.read_bytes()
        extracted = extract_text_from_docx_bytes(raw_bytes)

        self.assertIn("Contact Header Span: neha.kulkarni@example.com | +1-555-0188", extracted)
        self.assertIn("Technical Experience Span | Backend Intern at MetricFlow", extracted)
        self.assertIn("Nested Stack | Python, FastAPI, Redis", extracted)
        self.assertIn("Cloud Lab Trainee at EdgeCompute", extracted)
        self.assertIn("EDUCATION", extracted)

        # Merged cells must not duplicate vertically or horizontally
        self.assertEqual(extracted.count("Contact Header Span: neha.kulkarni@example.com"), 1)
        self.assertEqual(extracted.count("Technical Experience Span"), 1)

        # Verify reading order: Name -> Contact -> Exp + Nested -> Cloud Lab -> Education
        pos_name = extracted.index("Neha Kulkarni")
        pos_contact = extracted.index("Contact Header Span")
        pos_intern = extracted.index("Backend Intern at MetricFlow")
        pos_nested = extracted.index("Nested Stack | Python, FastAPI, Redis")
        pos_cloud = extracted.index("Cloud Lab Trainee at EdgeCompute")
        pos_edu = extracted.index("EDUCATION")
        self.assertTrue(pos_name < pos_contact < pos_intern < pos_nested < pos_cloud < pos_edu)

    def test_headers_footers_and_textboxes_extracted_in_order_without_alternate_duplicates(self):
        self.assertTrue(HDR_FTR_TEXTBOX_DOCX.exists())
        raw_bytes = HDR_FTR_TEXTBOX_DOCX.read_bytes()
        extracted = extract_text_from_docx_bytes(raw_bytes)

        # Header in exact multi-line order, Choice/Fallback textbox once, VML textbox once, Footer at end
        self.assertIn("Header Line 1: Vikram Nair", extracted)
        self.assertIn("Header Line 2: vikram.nair@example.com | +1-555-0177", extracted)
        self.assertIn("TextBox Skills Unique Line: Python, Go, Docker, Kafka", extracted)
        self.assertIn("VML Certifications Box: AWS Solutions Architect Associate", extracted)
        self.assertIn("Footer Notice: github.com/vikramnair-example", extracted)

        self.assertEqual(
            extracted.count("TextBox Skills Unique Line: Python, Go, Docker, Kafka"),
            1,
        )

        # Order check: Header1 -> Header2 -> Summary -> TextBox1 -> VML TextBox -> Education -> Footer
        p_h1 = extracted.index("Header Line 1: Vikram Nair")
        p_h2 = extracted.index("Header Line 2: vikram.nair@example.com")
        p_sum = extracted.index("SUMMARY")
        p_tb = extracted.index("TextBox Skills Unique Line")
        p_vml = extracted.index("VML Certifications Box")
        p_edu = extracted.index("EDUCATION")
        p_ftr = extracted.index("Footer Notice: github.com/vikramnair-example")
        self.assertTrue(p_h1 < p_h2 < p_sum < p_tb < p_vml < p_edu < p_ftr)

        # Also verify extract_text_from_docx() returns headers/footers/textboxes in same order
        if pdf_reader.docx is None:
            with patch.object(pdf_reader, "docx", _make_stub_docx_module()):
                via_docx_fn = extract_text_from_docx(str(HDR_FTR_TEXTBOX_DOCX))
        else:
            via_docx_fn = extract_text_from_docx(str(HDR_FTR_TEXTBOX_DOCX))
        self.assertEqual(via_docx_fn.count("TextBox Skills Unique Line"), 1)
        self.assertIn("Footer Notice: github.com/vikramnair-example", via_docx_fn)


if __name__ == "__main__":
    unittest.main()
