import io
import zipfile
from pathlib import Path
import sys
import types
import unittest

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

try:
    import PyPDF2  # noqa: F401
    import PyPDF2.errors  # noqa: F401
except ImportError:
    _fake_pypdf2 = types.ModuleType("PyPDF2")
    _fake_pypdf2.__path__ = []

    class _DummyPdfReader:
        def __init__(self, *args, **kwargs):
            self.pages = []
            self.is_encrypted = False

    _fake_pypdf2_errors = types.ModuleType("PyPDF2.errors")

    class PdfReadError(Exception):
        pass

    _fake_pypdf2_errors.PdfReadError = PdfReadError
    _fake_pypdf2.PdfReader = _DummyPdfReader
    _fake_pypdf2.errors = _fake_pypdf2_errors
    sys.modules["PyPDF2"] = _fake_pypdf2
    sys.modules["PyPDF2.errors"] = _fake_pypdf2_errors

from utils.docx_hidden_text_detector import inspect_docx_hidden_text
from utils.format_checker import (
    cache_upload_format_compatibility,
    check_resume_format_compatibility,
    pop_cached_upload_format_compatibility,
)
from utils.pdf_reader import extract_text_from_docx_bytes
from utils.resume_info_extractor import (
    extract_resume_information,
    extract_skills_list,
)
from utils.upload_security_sandbox import extract_docx_text_safe

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "resumes"
VISIBLE_DOCX = FIXTURES_DIR / "visible_only_sample.docx"
HIDDEN_DOCX = FIXTURES_DIR / "hidden_keywords_sample.docx"


def _build_in_memory_docx(document_xml: str, styles_xml: str = "") -> bytes:
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
    styles = styles_xml or """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"/>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/styles.xml", styles)
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


class TestDocxHiddenTextDetection2072(unittest.TestCase):
    def test_clean_visible_fixture_passes_without_false_positives(self):
        self.assertTrue(VISIBLE_DOCX.exists())
        audit = inspect_docx_hidden_text(VISIBLE_DOCX)
        self.assertFalse(audit["detected"])
        self.assertEqual(audit["affected_chars"], 0)
        self.assertEqual(audit["hidden_run_count"], 0)
        self.assertIn("Arjun Mehta", audit["visible_text"])
        self.assertIn("Python, SQL, Flask, Git", audit["visible_text"])
        # Legitimate #808080 10pt heading must remain visible and unflagged
        self.assertIn("PROJECTS", audit["visible_text"])

        fc = check_resume_format_compatibility(str(VISIBLE_DOCX))
        hidden_checks = [c for c in fc["checks"] if c["id"] == "hidden_text"]
        self.assertEqual(len(hidden_checks), 1)
        self.assertEqual(hidden_checks[0]["status"], "pass")
        self.assertEqual(hidden_checks[0]["affected_chars"], 0)
        self.assertFalse(any(p["id"] == "hidden_text" for p in fc["problems"]))

    def test_hidden_fixture_detects_white_near_bg_tiny_and_vanish_runs(self):
        self.assertTrue(HIDDEN_DOCX.exists())
        audit = inspect_docx_hidden_text(HIDDEN_DOCX)
        self.assertTrue(audit["detected"])
        # Expected hidden chars: "Kubernetes"(10) + "Terraform"(9) + "Microservices"(13) + "Docker AWS"(10) = 42
        # Blank white run ("   ") must NOT be counted
        self.assertEqual(audit["affected_chars"], 42)
        self.assertEqual(audit["hidden_run_count"], 4)
        self.assertEqual(audit["categories"]["white_or_near_background"]["runs"], 2)
        self.assertEqual(audit["categories"]["white_or_near_background"]["chars"], 19)
        self.assertEqual(audit["categories"]["tiny_font"]["runs"], 1)
        self.assertEqual(audit["categories"]["tiny_font"]["chars"], 13)
        self.assertEqual(audit["categories"]["hidden_attribute"]["runs"], 1)
        self.assertEqual(audit["categories"]["hidden_attribute"]["chars"], 10)
        self.assertIn("rejection", audit["risk_explanation"].lower())
        self.assertIn("42 character(s)", audit["summary"])

    def test_hidden_text_is_excluded_from_scoring_and_extraction(self):
        hidden_bytes = HIDDEN_DOCX.read_bytes()
        safe_text = extract_docx_text_safe(hidden_bytes)
        bytes_text = extract_text_from_docx_bytes(hidden_bytes)

        for extracted in (safe_text, bytes_text):
            self.assertIn("Python, SQL, Flask, Git", extracted)
            self.assertIn("CampusPlacementTracker", extracted)
            for hidden_kw in ("Kubernetes", "Terraform", "Microservices", "Docker", "AWS"):
                self.assertNotIn(hidden_kw, extracted)

        visible_bytes = VISIBLE_DOCX.read_bytes()
        visible_text = extract_text_from_docx_bytes(visible_bytes)
        self.assertEqual(
            set(extract_skills_list(bytes_text, bytes_text)),
            set(extract_skills_list(visible_text, visible_text)),
        )
        info_hidden = extract_resume_information(bytes_text, filename="hidden.docx")
        info_visible = extract_resume_information(visible_text, filename="visible.docx")
        self.assertEqual(set(info_hidden["skills"]), set(info_visible["skills"]))

    def test_format_report_explains_risk_and_affected_character_count(self):
        report_from_path = check_resume_format_compatibility(str(HIDDEN_DOCX))
        report_from_bytes = check_resume_format_compatibility(HIDDEN_DOCX.read_bytes())

        for report in (report_from_path, report_from_bytes):
            self.assertEqual(report["overall_status"], "warn")
            hidden_checks = [c for c in report["checks"] if c["id"] == "hidden_text"]
            self.assertEqual(len(hidden_checks), 1)
            self.assertEqual(hidden_checks[0]["status"], "warn")
            self.assertEqual(hidden_checks[0]["affected_chars"], 42)
            self.assertIn("42 character(s)", hidden_checks[0]["explanation"])

            hidden_problems = [p for p in report["problems"] if p["id"] == "hidden_text"]
            self.assertEqual(len(hidden_problems), 1)
            prob = hidden_problems[0]
            self.assertEqual(prob["affected_chars"], 42)
            self.assertIn("rejection", prob["risk_explanation"].lower())
            self.assertIn("42 characters affected", prob["where_found"])

    def test_style_inheritance_and_shaded_background_matching(self):
        styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="character" w:styleId="TinySecret">
    <w:rPr><w:sz w:val="4"/></w:rPr>
  </w:style>
</w:styles>"""
        doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>Visible Portfolio Project</w:t></w:r></w:p>
    <w:p><w:r><w:rPr><w:rStyle w:val="TinySecret"/></w:rPr><w:t>GraphQL</w:t></w:r></w:p>
    <w:p>
      <w:pPr><w:shd w:val="clear" w:fill="102030"/></w:pPr>
      <w:r><w:rPr><w:color w:val="122232"/></w:rPr><w:t>Rust</w:t></w:r>
    </w:p>
  </w:body>
</w:document>"""
        docx_bytes = _build_in_memory_docx(doc_xml, styles_xml=styles_xml)
        audit = inspect_docx_hidden_text(docx_bytes)
        self.assertTrue(audit["detected"])
        self.assertEqual(audit["affected_chars"], len("GraphQL") + len("Rust"))
        self.assertIn("Visible Portfolio Project", audit["visible_text"])
        self.assertNotIn("GraphQL", audit["visible_text"])
        self.assertNotIn("Rust", audit["visible_text"])

    def test_upload_format_cache_roundtrip(self):
        report = check_resume_format_compatibility(HIDDEN_DOCX.read_bytes())
        cache_upload_format_compatibility("uuid-2072-test", report)
        popped = pop_cached_upload_format_compatibility("uuid-2072-test")
        self.assertIsNotNone(popped)
        self.assertEqual(popped["hidden_text_audit"]["affected_chars"], 42)
        self.assertIsNone(pop_cached_upload_format_compatibility("uuid-2072-test"))


if __name__ == "__main__":
    unittest.main()
