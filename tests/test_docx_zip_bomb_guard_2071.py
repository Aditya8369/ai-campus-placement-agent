import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile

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

import config
from utils import pdf_reader
from utils.docx_archive_guard import get_docx_archive_limits, validate_docx_archive
from utils.pdf_reader import (
    extract_text_from_docx,
    extract_text_from_docx_bytes,
    extract_text_from_file,
    validate_docx_content,
    validate_resume_file,
)
from utils.upload_security_sandbox import UploadSecurityError, inspect_docx_security

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_normal_docx_bytes() -> bytes:
    content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
    doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p><w:r><w:t>Meera Kulkarni - Software Developer | Python, Flask, PostgreSQL, Docker, React.</w:t></w:r></w:p>
    <w:p><w:r><w:t>Built scalable placement analytics services and automated test suites cleanly.</w:t></w:r></w:p>
  </w:body>
</w:document>"""

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _make_compression_bomb_docx_bytes(repetitions: int = 300_000) -> bytes:
    """Create a small compressed DOCX archive whose XML expands to hundreds of KB."""
    payload = "A" * repetitions
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{payload}</w:t></w:r></w:p></w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _make_many_entries_docx_bytes(entry_count: int = 12) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", "<w:document><w:body/></w:document>")
        for idx in range(entry_count - 1):
            zf.writestr(f"word/part_{idx}.xml", f"<part>{idx}</part>")
    return buf.getvalue()


class TestDocxZipBombGuard2071(unittest.TestCase):
    def test_normal_docx_passes_all_guards_and_extracts(self):
        normal_bytes = _make_normal_docx_bytes()
        guard = validate_docx_archive(normal_bytes)
        self.assertTrue(guard["safe"])
        self.assertEqual(guard["entry_count"], 3)
        self.assertLess(guard["compression_ratio"], 10.0)

        ok, err = validate_docx_content(io.BytesIO(normal_bytes))
        self.assertTrue(ok, msg=err)
        ok_res, err_res = validate_resume_file(io.BytesIO(normal_bytes), filename="normal_resume.docx")
        self.assertTrue(ok_res, msg=err_res)

        extracted = extract_text_from_docx_bytes(normal_bytes)
        self.assertIn("Meera Kulkarni", extracted)

    def test_compression_ratio_bomb_rejected_with_plain_language_before_parsing(self):
        bomb_bytes = _make_compression_bomb_docx_bytes(repetitions=250_000)
        # Verify the compressed archive itself is tiny (just a few KB)
        self.assertLess(len(bomb_bytes), 4096)

        res = validate_docx_archive(bomb_bytes)
        self.assertFalse(res["safe"])
        self.assertEqual(res["reason"], "excessive_compression_ratio")
        self.assertIn("rejected", res["message"].lower())
        self.assertIn("memory", res["message"].lower())

        ok, err = validate_resume_file(io.BytesIO(bomb_bytes), filename="tiny_bomb.docx")
        self.assertFalse(ok)
        self.assertIn("compression ratio limit", err.lower())

        with tempfile.TemporaryDirectory() as tmpdir:
            bomb_path = Path(tmpdir) / "bomb.docx"
            bomb_path.write_bytes(bomb_bytes)

            called = {"opened": False}

            class _FailIfOpenedDocxModule:
                @staticmethod
                def Document(*_args, **_kwargs):
                    called["opened"] = True
                    raise AssertionError("docx.Document must never be called on a ZIP bomb!")

            with patch.object(pdf_reader, "docx", _FailIfOpenedDocxModule):
                with self.assertRaises(ValueError) as ctx:
                    extract_text_from_docx(str(bomb_path))
                self.assertFalse(called["opened"])
                self.assertIn("rejected before opening", str(ctx.exception).lower())

                with self.assertRaises(ValueError) as ctx_file:
                    extract_text_from_file(bomb_bytes, filename="bomb.docx")
                self.assertFalse(called["opened"])
                self.assertIn("memory", str(ctx_file.exception).lower())

    def test_uncompressed_size_and_entry_count_limits_are_enforced_and_configurable(self):
        oversized_bytes = _make_compression_bomb_docx_bytes(repetitions=40_000)
        many_entries_bytes = _make_many_entries_docx_bytes(entry_count=15)

        with patch.dict(
            os.environ,
            {
                "MAX_DOCX_ENTRIES": "10",
                "MAX_DOCX_UNCOMPRESSED_BYTES": "10240",
                "MAX_DOCX_COMPRESSION_RATIO": "100.0",
            },
        ):
            entries_lim, bytes_lim, ratio_lim = get_docx_archive_limits()
            self.assertEqual((entries_lim, bytes_lim, ratio_lim), (10, 10240, 100.0))

            res_entries = validate_docx_archive(many_entries_bytes)
            self.assertFalse(res_entries["safe"])
            self.assertEqual(res_entries["reason"], "too_many_entries")
            self.assertIn("too many internal files", res_entries["message"].lower())

            res_size = validate_docx_archive(oversized_bytes)
            self.assertFalse(res_size["safe"])
            self.assertEqual(res_size["reason"], "oversized_uncompressed")
            self.assertIn("unusually large", res_size["message"].lower())

            with self.assertRaises(UploadSecurityError):
                inspect_docx_security(many_entries_bytes)
            with self.assertRaises(UploadSecurityError):
                inspect_docx_security(oversized_bytes)

    def test_limits_are_exposed_in_config_and_documented(self):
        self.assertGreater(config.MAX_DOCX_ENTRIES, 0)
        self.assertGreater(config.MAX_DOCX_UNCOMPRESSED_BYTES, 1024)
        self.assertGreater(config.MAX_DOCX_COMPRESSION_RATIO, 1.0)

        env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for var_name in (
            "MAX_DOCX_ENTRIES",
            "MAX_DOCX_UNCOMPRESSED_BYTES",
            "MAX_DOCX_COMPRESSION_RATIO",
        ):
            self.assertIn(var_name, env_example)
            self.assertIn(var_name, readme)


if __name__ == "__main__":
    unittest.main()
