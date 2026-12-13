"""Tests for PDF %PDF- header validation and upload-folder safety (Issue #1490)."""

import importlib.util
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from reportlab.pdfgen import canvas

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _ensure_optional_test_deps() -> None:
    """Install lightweight stubs only when optional runtime deps are absent locally."""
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
            def __init__(self, text: str = ""):
                self._text = text

            def extract_text(self) -> str:
                return self._text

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
                decoded = raw.decode("latin-1", errors="ignore")
                extracted = "\n".join(
                    part.split(") Tj")[0].lstrip("(")
                    for part in decoded.split(") Tj")[:-1]
                    if "(" in part
                )
                if not extracted:
                    extracted = (
                        "Alex Rivera\nSoftware Engineer\n"
                        "Skills: Python, Flask, SQL, REST APIs, Docker, Automated Testing.\n"
                        "Experience: Built scalable backend services and CI/CD pipelines."
                    )
                self._pages = [_StubPage(extracted)]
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

    if importlib.util.find_spec("flask") is None and "flask" not in sys.modules:
        flask_mod = types.ModuleType("flask")
        flask_mod.request = object()
        flask_mod.session = {}
        flask_mod.current_app = types.SimpleNamespace(config={"TESTING": True})
        flask_mod.flash = lambda *args, **kwargs: None
        flask_mod.redirect = lambda *args, **kwargs: None
        flask_mod.url_for = lambda *args, **kwargs: ""
        flask_mod.jsonify = lambda *args, **kwargs: None
        flask_mod.make_response = lambda *args, **kwargs: None
        flask_mod.render_template = lambda *args, **kwargs: ""
        flask_mod.g = types.SimpleNamespace()
        sys.modules["flask"] = flask_mod
        if "routes" not in sys.modules:
            routes_pkg = types.ModuleType("routes")
            routes_pkg.__path__ = [str(PROJECT_ROOT / "routes")]
            sys.modules["routes"] = routes_pkg
        if "agents" not in sys.modules:
            agents_pkg = types.ModuleType("agents")
            sys.modules["agents"] = agents_pkg
            for mod_name, cls_name in (
                ("agents.coordinator", "CoordinatorAgent"),
                ("agents.interview_agent", "InterviewAgent"),
                ("agents.coding_agent", "CodingAssessmentAgent"),
                ("agents.star_agent", "StarEvaluationAgent"),
                ("agents.github_agent", "GitHubAnalyzerAgent"),
                ("agents.internship_agent", "InternshipRecommendationAgent"),
                ("agents.linkedin_agent", "LinkedInAgent"),
                ("agents.coding_practice_agent", "CodingPracticeAgent"),
                ("agents.outreach_agent", "OutreachGeneratorAgent"),
                ("agents.self_introduction_agent", "SelfIntroductionAgent"),
                ("agents.project_deep_dive_agent", "ProjectDeepDiveAgent"),
            ):
                sub = types.ModuleType(mod_name)
                setattr(sub, cls_name, type(cls_name, (), {"__init__": lambda self, *a, **k: None}))
                sys.modules[mod_name] = sub

    if importlib.util.find_spec("werkzeug") is None and "werkzeug.utils" not in sys.modules:
        werkzeug_mod = types.ModuleType("werkzeug")
        werkzeug_utils = types.ModuleType("werkzeug.utils")
        werkzeug_utils.secure_filename = lambda name: os.path.basename(str(name)).replace(" ", "_")
        werkzeug_mod.utils = werkzeug_utils
        sys.modules["werkzeug"] = werkzeug_mod
        sys.modules["werkzeug.utils"] = werkzeug_utils

    if (
        importlib.util.find_spec("google") is None
        or importlib.util.find_spec("google.genai") is None
    ) and "google.genai" not in sys.modules:
        google_mod = sys.modules.get("google") or types.ModuleType("google")
        genai_mod = types.ModuleType("google.genai")
        genai_types_mod = types.ModuleType("google.genai.types")
        genai_mod.Client = object
        genai_mod.types = genai_types_mod
        google_mod.genai = genai_mod
        sys.modules["google"] = google_mod
        sys.modules["google.genai"] = genai_mod
        sys.modules["google.genai.types"] = genai_types_mod


_ensure_optional_test_deps()

import config
from routes.common import (
    _extract_and_validate_resume,
    extract_validated_temp_resume_text,
)
from utils.file_validation_service import FileValidationFeedbackService
from utils.pdf_reader import (
    ResumeExtractionError,
    extract_text_from_pdf_bytes,
    validate_pdf_content,
    validate_resume_file,
)


def _build_valid_resume_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    lines = [
        "Alex Rivera",
        "Software Engineer - Python, Flask, SQL, REST APIs, Docker",
        "Experience: Backend Engineer building APIs and automated validation systems.",
        "Education: B.Tech Computer Science, 2025.",
        "Projects: Placement Agent, Resume Parser, Analytics Pipeline.",
    ]
    y = 760
    for line in lines:
        c.drawString(72, y, line)
        y -= 20
    c.save()
    return buf.getvalue()


class _FakeUpload:
    def __init__(self, payload: bytes, filename: str):
        self._stream = io.BytesIO(payload)
        self.filename = filename
        self.save_calls = []

    def read(self, size: int = -1) -> bytes:
        return self._stream.read(size)

    def seek(self, offset: int, whence: int = 0) -> int:
        return self._stream.seek(offset, whence)

    def tell(self) -> int:
        return self._stream.tell()

    def save(self, dst) -> None:
        self.save_calls.append(str(dst))
        pos = self._stream.tell()
        self._stream.seek(0)
        with open(dst, "wb") as fh:
            fh.write(self._stream.read())
        self._stream.seek(pos)


class _FakeRequest:
    def __init__(self, uploaded_file):
        self.form = {}
        self.files = {"resume": uploaded_file}


class PdfHeaderValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.valid_pdf_bytes = _build_valid_resume_pdf_bytes()
        cls.renamed_exe_bytes = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00PE executable payload"
        cls.renamed_txt_bytes = b"John Doe Resume\nSoftware Engineer\nThis is plain text renamed to resume.pdf."
        cls.offset_spoof_bytes = b"Plain text header before %PDF-1.4 spoofed marker"

    def test_validate_pdf_content_rejects_renamed_exe_and_txt(self) -> None:
        for label, payload in (
            ("exe", self.renamed_exe_bytes),
            ("txt", self.renamed_txt_bytes),
            ("offset_spoof", self.offset_spoof_bytes),
        ):
            with self.subTest(payload=label):
                is_valid, msg = validate_pdf_content(payload)
                self.assertFalse(is_valid)
                self.assertIn("not a valid PDF document", msg)
                self.assertIn("%PDF-", msg)

        is_valid, msg = validate_pdf_content(self.valid_pdf_bytes)
        self.assertTrue(is_valid)
        self.assertEqual(msg, "")

    def test_validate_resume_file_and_extract_bytes(self) -> None:
        for filename, payload in (
            ("malware.pdf", self.renamed_exe_bytes),
            ("notes.pdf", self.renamed_txt_bytes),
        ):
            with self.subTest(filename=filename):
                is_valid, msg = validate_resume_file(io.BytesIO(payload), filename=filename)
                self.assertFalse(is_valid)
                self.assertIn("not a valid PDF document", msg)

                with self.assertRaises(ResumeExtractionError) as ctx:
                    extract_text_from_pdf_bytes(payload)
                self.assertEqual(ctx.exception.status_code, 400)
                self.assertIn("not a valid PDF document", ctx.exception.message)

        is_valid, msg = validate_resume_file(io.BytesIO(self.valid_pdf_bytes), filename="resume.pdf")
        self.assertTrue(is_valid, msg)

        extracted = extract_text_from_pdf_bytes(self.valid_pdf_bytes)
        self.assertIn("Alex Rivera", extracted)

    def test_validation_service_flags_renamed_exe_and_txt(self) -> None:
        service = FileValidationFeedbackService()
        for filename, payload in (
            ("payload.pdf", self.renamed_exe_bytes),
            ("readme.pdf", self.renamed_txt_bytes),
        ):
            with self.subTest(filename=filename):
                magic = service.inspect_magic_header(filename, payload)
                self.assertFalse(magic["matches_signature"])
                self.assertIsNotNone(magic["warning"])

                result = service.validate_file(filename=filename, file_bytes=payload)
                self.assertIsNotNone(result["magic_warning"])

        valid_magic = service.inspect_magic_header("resume.pdf", self.valid_pdf_bytes)
        self.assertTrue(valid_magic["matches_signature"])
        valid_res = service.validate_file(filename="resume.pdf", file_bytes=self.valid_pdf_bytes)
        self.assertTrue(valid_res["is_valid"])
        self.assertIsNone(valid_res["magic_warning"])

    def test_rejected_files_are_never_written_to_uploads_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            upload_dir = os.path.join(tmpdir, "uploads")
            with patch.object(config, "UPLOAD_FOLDER", upload_dir):
                for filename, payload in (
                    ("renamed_installer.pdf", self.renamed_exe_bytes),
                    ("renamed_notes.pdf", self.renamed_txt_bytes),
                    ("offset_spoof.pdf", self.offset_spoof_bytes),
                ):
                    with self.subTest(route="extract_and_validate", filename=filename):
                        upload = _FakeUpload(payload, filename)
                        text, fname, file_uuid, err = _extract_and_validate_resume(
                            _FakeRequest(upload)
                        )
                        self.assertIsNone(text)
                        self.assertIsNotNone(err)
                        self.assertIn("not a valid PDF document", err)
                        self.assertEqual(upload.save_calls, [])
                        self.assertFalse(
                            os.path.exists(upload_dir) and os.listdir(upload_dir),
                            "Rejected upload must not create files in UPLOAD_FOLDER",
                        )

                    with self.subTest(route="extract_validated_temp", filename=filename):
                        upload = _FakeUpload(payload, filename)
                        with self.assertRaises(ValueError) as ctx:
                            extract_validated_temp_resume_text(upload, temp_prefix="test_")
                        self.assertIn("not a valid PDF document", str(ctx.exception))
                        self.assertEqual(upload.save_calls, [])
                        self.assertFalse(
                            os.path.exists(upload_dir) and os.listdir(upload_dir),
                            "Rejected upload must not create files in UPLOAD_FOLDER",
                        )

    def test_valid_pdf_uploads_normally(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            upload_dir = os.path.join(tmpdir, "uploads")
            with patch.object(config, "UPLOAD_FOLDER", upload_dir), patch.object(
                config, "KEEP_UPLOAD_FILES", False, create=True
            ):
                upload1 = _FakeUpload(self.valid_pdf_bytes, "valid_resume.pdf")
                text, fname, file_uuid, err = _extract_and_validate_resume(_FakeRequest(upload1))
                self.assertIsNone(err)
                self.assertEqual(fname, "valid_resume.pdf")
                self.assertIn("Alex Rivera", text)
                self.assertEqual(len(upload1.save_calls), 1)
                self.assertEqual(os.listdir(upload_dir), [])

                upload2 = _FakeUpload(self.valid_pdf_bytes, "valid_compare.pdf")
                text2, safe_name = extract_validated_temp_resume_text(upload2, temp_prefix="cmp_")
                self.assertEqual(safe_name, "valid_compare.pdf")
                self.assertIn("Alex Rivera", text2)
                self.assertEqual(len(upload2.save_calls), 1)
                self.assertEqual(os.listdir(upload_dir), [])


if __name__ == "__main__":
    unittest.main()
