"""Tests for graceful handling of encrypted / password-protected PDFs (Issue #1491)."""

import importlib.util
import io
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _ensure_optional_test_deps() -> None:
    """Install lightweight stubs only when PyPDF2/dotenv are absent in the local environment."""
    if importlib.util.find_spec("dotenv") is None and "dotenv" not in sys.modules:
        dotenv_mod = types.ModuleType("dotenv")
        dotenv_mod.load_dotenv = lambda *args, **kwargs: None
        sys.modules["dotenv"] = dotenv_mod

    if importlib.util.find_spec("PyPDF2") is None and "PyPDF2" not in sys.modules:
        pypdf2_mod = types.ModuleType("PyPDF2")
        errors_mod = types.ModuleType("PyPDF2.errors")

        class PyPDFError(Exception):
            pass

        class PdfReadError(PyPDFError):
            pass

        class FileNotDecryptedError(PdfReadError):
            pass

        class DependencyError(PyPDFError):
            pass

        class _StubPage:
            def extract_text(self) -> str:
                return ""

        class StubPdfReader:
            def __init__(self, stream_or_path):
                if isinstance(stream_or_path, (str, os.PathLike)):
                    with open(stream_or_path, "rb") as fh:
                        raw = fh.read()
                elif hasattr(stream_or_path, "read"):
                    pos = stream_or_path.tell() if hasattr(stream_or_path, "seek") else None
                    raw = stream_or_path.read()
                    if pos is not None:
                        stream_or_path.seek(pos)
                else:
                    raw = b""

                if not raw.startswith(b"%PDF-"):
                    raise PdfReadError("EOF marker not found")

                self.is_encrypted = b"/Encrypt" in raw
                self._pages = [_StubPage()]
                self.metadata = {}

            @property
            def pages(self):
                if self.is_encrypted:
                    raise FileNotDecryptedError("File has not been decrypted")
                return self._pages

        errors_mod.PyPDFError = PyPDFError
        errors_mod.PdfReadError = PdfReadError
        errors_mod.FileNotDecryptedError = FileNotDecryptedError
        errors_mod.DependencyError = DependencyError

        pypdf2_mod.PdfReader = StubPdfReader
        pypdf2_mod.errors = errors_mod
        sys.modules["PyPDF2"] = pypdf2_mod
        sys.modules["PyPDF2.errors"] = errors_mod


_ensure_optional_test_deps()

from PyPDF2.errors import DependencyError, FileNotDecryptedError
from utils.file_validation_service import FileValidationFeedbackService
from utils.format_checker import check_pdf_format_compatibility
from utils.pdf_page_issue_detector import analyze_pdf_page_issues
from utils.pdf_reader import (
    PasswordProtectedPDFError,
    ResumeExtractionError,
    extract_resume_input,
    extract_text_from_pdf,
    extract_text_from_pdf_bytes,
)

ENCRYPTED_SAMPLE_PATH = PROJECT_ROOT / "tests" / "fixtures" / "resumes" / "encrypted_sample.pdf"


class _MockFileStorage:
    def __init__(self, payload: bytes, filename: str = "encrypted_sample.pdf"):
        self.stream = io.BytesIO(payload)
        self.filename = filename

    def read(self, size: int = -1) -> bytes:
        return self.stream.read(size)

    def seek(self, offset: int, whence: int = 0) -> int:
        return self.stream.seek(offset, whence)

    def tell(self) -> int:
        return self.stream.tell()


class EncryptedPdfHandlingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        assert ENCRYPTED_SAMPLE_PATH.exists(), f"Missing fixture: {ENCRYPTED_SAMPLE_PATH}"
        cls.encrypted_bytes = ENCRYPTED_SAMPLE_PATH.read_bytes()

    def _assert_friendly_unlocked_message(self, message: str) -> None:
        lower = message.lower()
        self.assertIn("please upload an unlocked copy", lower)
        self.assertNotIn("traceback", lower)
        self.assertNotIn("filenotdecryptederror", lower)
        self.assertNotIn("dependencyerror", lower)
        self.assertNotIn('file "', lower)

    def test_sample_fixture_is_valid_encrypted_pdf(self) -> None:
        self.assertTrue(self.encrypted_bytes.startswith(b"%PDF-"))
        self.assertIn(b"/Encrypt", self.encrypted_bytes)

    def test_extract_text_from_pdf_raises_friendly_error(self) -> None:
        with self.assertRaises(PasswordProtectedPDFError) as ctx:
            extract_text_from_pdf(str(ENCRYPTED_SAMPLE_PATH))
        self._assert_friendly_unlocked_message(str(ctx.exception))

    def test_extract_text_from_pdf_bytes_raises_friendly_error(self) -> None:
        with self.assertRaises(ResumeExtractionError) as ctx:
            extract_text_from_pdf_bytes(self.encrypted_bytes)
        self.assertEqual(ctx.exception.status_code, 400)
        self._assert_friendly_unlocked_message(ctx.exception.message)

    def test_extract_resume_input_handles_encrypted_pdf_upload(self) -> None:
        upload = _MockFileStorage(self.encrypted_bytes, "encrypted_sample.pdf")
        with self.assertRaises(ResumeExtractionError) as ctx:
            extract_resume_input(uploaded_file=upload)
        self._assert_friendly_unlocked_message(ctx.exception.message)

    def test_aes_dependency_error_is_handled_gracefully(self) -> None:
        mock_reader = MagicMock()
        mock_reader.is_encrypted = False
        type(mock_reader).pages = property(
            lambda _self: (_ for _ in ()).throw(
                DependencyError("PyCryptodome is required for AES algorithm")
            )
        )

        with patch("utils.pdf_reader.PdfReader", return_value=mock_reader):
            with self.assertRaises(ResumeExtractionError) as bytes_ctx:
                extract_text_from_pdf_bytes(self.encrypted_bytes)
            self._assert_friendly_unlocked_message(bytes_ctx.exception.message)

            with self.assertRaises(PasswordProtectedPDFError) as path_ctx:
                extract_text_from_pdf(str(ENCRYPTED_SAMPLE_PATH))
            self._assert_friendly_unlocked_message(str(path_ctx.exception))

    def test_file_not_decrypted_error_on_pages_is_handled_gracefully(self) -> None:
        mock_reader = MagicMock()
        mock_reader.is_encrypted = False
        type(mock_reader).pages = property(
            lambda _self: (_ for _ in ()).throw(FileNotDecryptedError("File has not been decrypted"))
        )

        with patch("utils.pdf_reader.PdfReader", return_value=mock_reader):
            with self.assertRaises(ResumeExtractionError) as bytes_ctx:
                extract_text_from_pdf_bytes(self.encrypted_bytes)
            self._assert_friendly_unlocked_message(bytes_ctx.exception.message)

            with self.assertRaises(PasswordProtectedPDFError) as path_ctx:
                extract_text_from_pdf(str(ENCRYPTED_SAMPLE_PATH))
            self._assert_friendly_unlocked_message(str(path_ctx.exception))

    def test_validation_service_detects_encrypted_pdf_without_crash(self) -> None:
        service = FileValidationFeedbackService()
        self.assertTrue(service.check_is_password_protected_pdf(self.encrypted_bytes))

        result = service.validate_file(
            filename="encrypted_sample.pdf",
            file_bytes=self.encrypted_bytes,
        )
        self.assertFalse(result["is_valid"])
        self.assertEqual(result["status"], "PASSWORD_PROTECTED")
        self._assert_friendly_unlocked_message(result["message"])

    def test_format_and_page_helpers_do_not_crash_on_encrypted_pdf(self) -> None:
        fmt_result = check_pdf_format_compatibility(self.encrypted_bytes)
        self.assertIsInstance(fmt_result, dict)

        page_result = analyze_pdf_page_issues(self.encrypted_bytes)
        self.assertIsInstance(page_result, dict)
        self.assertFalse(page_result["success"])
        self.assertIn("please upload an unlocked copy", str(page_result.get("summary_message", "")).lower())


if __name__ == "__main__":
    unittest.main()
