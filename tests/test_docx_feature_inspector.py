"""Tests for utils.docx_feature_inspector."""

import io
import unittest
import zipfile

from utils.docx_feature_inspector import (
    DOCXFeatureWarningReport,
    inspect_docx_bytes_for_unsupported_features,
    inspect_docx_xml_for_unsupported_features,
)


def _make_docx_bytes(document_xml: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


class TestDOCXFeatureInspector(unittest.TestCase):
    """Unit tests for explaining unsupported DOCX features during extraction."""

    def test_detects_text_boxes_and_embedded_objects_in_xml(self):
        xml = "<w:document><w:body><w:txbxContent>Sidebar</w:txbxContent><w:object/></w:body></w:document>"
        report = inspect_docx_xml_for_unsupported_features(xml)
        self.assertIsInstance(report, DOCXFeatureWarningReport)
        self.assertTrue(report.has_warnings)
        self.assertIn("Text boxes", report.detected_features)
        self.assertIn("Embedded objects", report.detected_features)
        self.assertIn("standard paragraphs", report.warning_message)

    def test_inspect_docx_bytes_reads_word_document_xml(self):
        docx_bytes = _make_docx_bytes("<w:document><w:body><w:drawing/></w:body></w:document>")
        report = inspect_docx_bytes_for_unsupported_features(docx_bytes)
        self.assertTrue(report.has_warnings)
        self.assertEqual(report.detected_features, ["Floating shapes or drawings"])

    def test_plain_docx_returns_no_warnings(self):
        docx_bytes = _make_docx_bytes("<w:document><w:body><w:p><w:t>Hello</w:t></w:p></w:body></w:document>")
        report = inspect_docx_bytes_for_unsupported_features(docx_bytes)
        self.assertFalse(report.has_warnings)
        self.assertEqual(report.detected_features, [])


if __name__ == "__main__":
    unittest.main()
