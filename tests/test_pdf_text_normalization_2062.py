"""
Unit tests for Issue #2062: PDF / Resume Text Normalization, Ligatures,
Line-Break Hyphens, Private-Use Icon Fonts, and Zero-Width Characters.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import types
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

# Minimal stubs ONLY when running under stripped system Python without dotenv/Flask/pypdf
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.__spec__ = importlib.machinery.ModuleSpec("dotenv", None)
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

if "flask" not in sys.modules and importlib.util.find_spec("flask") is None:
    _flask_stub = types.ModuleType("flask")
    _flask_stub.__spec__ = importlib.machinery.ModuleSpec("flask", None)
    _flask_stub.has_request_context = lambda: False
    _flask_stub.has_app_context = lambda: False
    _flask_stub.session = {}
    _flask_stub.g = types.SimpleNamespace()
    _flask_stub.request = types.SimpleNamespace(headers={}, args={}, path="/", remote_addr="127.0.0.1")
    _flask_stub.jsonify = lambda *a, **kw: (a[0] if a else kw)
    _flask_stub.current_app = types.SimpleNamespace(config={})
    sys.modules["flask"] = _flask_stub

_HAS_PYPDF2 = importlib.util.find_spec("PyPDF2") is not None

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.text_cleaner import (  # noqa: E402
    expand_ligatures,
    join_hyphenated_line_breaks,
    normalize_resume_text,
    remove_private_use_and_zero_width,
)


class TestUnicodeNfkcAndLigatures(unittest.TestCase):
    def test_ligatures_expanded_and_unicode_nfkc_normalized(self) -> None:
        sample = "Build \ufb01nance work\ufb02ows with e\ufb03cient a\ufb04uent pro\ufb01les and o\ufb00line cache."
        expanded = expand_ligatures(sample)
        self.assertEqual(
            expanded,
            "Build finance workflows with efficient affluent profiles and offline cache.",
        )

        # Compatibility NFKC forms (fullwidth ASCII + IJ ligature + superscripts)
        nfkc_sample = "\uff30\uff59\uff54\uff48\uff4f\uff4e\u3000\uff13\uff0e\uff11\uff12 \u0133 O(n\u00b2)"
        normalized = normalize_resume_text(nfkc_sample, store_raw=False)
        self.assertEqual(normalized, "Python 3.12 ij O(n2)")


class TestHyphenatedLineBreaks(unittest.TestCase):
    def test_line_end_hyphens_rejoined_and_real_hyphens_preserved(self) -> None:
        sample = (
            "Full-stack software develop-\nment using micro-\r\n  services, "
            "object-oriented design, end-to-end tests, "
            "imple\u2010\nmentation, develop-\u200b\nment, and e-commerce."
        )
        normalized = normalize_resume_text(sample, store_raw=False)

        self.assertIn("development", normalized)
        self.assertIn("microservices", normalized)
        self.assertIn("implementation", normalized)
        self.assertIn("Full-stack", normalized)
        self.assertIn("object-oriented", normalized)
        self.assertIn("end-to-end", normalized)
        self.assertIn("e-commerce", normalized)
        self.assertNotIn("develop-\n", normalized)

    def test_soft_hyphen_helper_direct(self) -> None:
        self.assertEqual(
            join_hyphenated_line_breaks("algo\u00adrithms for full-stack develop-\nment"),
            "algorithms for full-stack development",
        )


class TestPrivateUseAndZeroWidthRemoval(unittest.TestCase):
    def test_contact_line_pua_icons_removed_without_turning_into_bullets(self) -> None:
        contact = (
            "\uf0e0 jane.doe@example.com | "
            "\uf095 +91-9876543210 | "
            "\uf08c linkedin.com/in/janedoe | "
            "\uf09b github.com/janedoe"
        )
        cleaned = normalize_resume_text(contact, store_raw=False)

        self.assertEqual(
            cleaned,
            "jane.doe@example.com | +91-9876543210 | linkedin.com/in/janedoe | github.com/janedoe",
        )
        for ch in cleaned:
            self.assertNotEqual(unicodedata.category(ch), "Co")

    def test_bmp_and_supplementary_pua_plus_zero_width_removed(self) -> None:
        dirty = (
            "\ue001 Py\u200bth\u200con\u200d, "
            "Re\u2060act\ufeff, \u200eNode\u200f.js\ufe0f, "
            "\U000F0123Docker\U0010ABCD"
        )
        stripped = remove_private_use_and_zero_width(dirty)
        self.assertNotIn("\ue001", stripped)
        self.assertNotIn("\U000F0123", stripped)
        self.assertNotIn("\U0010ABCD", stripped)
        self.assertNotIn("\u200b", stripped)
        self.assertNotIn("\u200c", stripped)
        self.assertNotIn("\u200d", stripped)
        self.assertNotIn("\u2060", stripped)
        self.assertNotIn("\ufeff", stripped)
        self.assertNotIn("\u200e", stripped)
        self.assertNotIn("\u200f", stripped)
        self.assertNotIn("\ufe0f", stripped)

        normalized = normalize_resume_text(dirty, store_raw=False)
        self.assertEqual(normalized, "Python, React, Node.js, Docker")

    def test_standard_pua_bullet_still_normalizes_for_lists(self) -> None:
        sample = "\uf0b7 Built scalable REST APIs in Python and FastAPI"
        normalized = normalize_resume_text(sample, store_raw=False)
        self.assertEqual(normalized, "• Built scalable REST APIs in Python and FastAPI")


@unittest.skipUnless(_HAS_PYPDF2, "PyPDF2 is not installed in system Python")
class TestPdfBytesExtractionIntegration(unittest.TestCase):
    def test_extract_text_from_pdf_bytes_normalizes_artifacts(self) -> None:
        from utils import pdf_reader

        fake_page = mock.MagicMock()
        fake_page.extract_text.return_value = (
            "\uf0e0 alex@campus.edu | \uf095 +91-9000011111\n"
            "Expe\ufb01ence in ﬁnance and full-stack software develop-\nment.\n"
            "Built Py\u200bthon micro-\nservices with zero\u2060-downtime deploy\ufb02ow."
        )
        fake_reader = mock.MagicMock()
        fake_reader.is_encrypted = False
        fake_reader.pages = [fake_page]

        with (
            mock.patch.object(pdf_reader, "scan_upload_before_parsing", return_value=None),
            mock.patch.object(pdf_reader, "PdfReader", return_value=fake_reader),
        ):
            extracted = pdf_reader.extract_text_from_pdf_bytes(b"%PDF-1.4 sample payload")

        self.assertIn("alex@campus.edu | +91-9000011111", extracted)
        self.assertIn("finance", extracted)
        self.assertIn("development.", extracted)
        self.assertIn("full-stack", extracted)
        self.assertIn("Python microservices", extracted)
        self.assertIn("deployflow.", extracted)
        self.assertNotIn("\uf0e0", extracted)
        self.assertNotIn("\uf095", extracted)
        self.assertNotIn("\u200b", extracted)
        self.assertNotIn("\u2060", extracted)


if __name__ == "__main__":
    unittest.main()
