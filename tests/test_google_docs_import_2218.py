"""
Tests for Public Google Docs & Google Drive Resume Import (#2218).

Verifies:
1. Public Google Docs and Google Drive links parse into valid export URLs and
   import plain text and PDF responses cleanly into the normal analysis pipeline.
2. Links to non-Google domains, non-HTTPS schemes, SSRF internal hosts, and
   off-domain redirects are rejected cleanly.
3. Private documents (401/403 HTTP status or HTML sign-in / request-access pages)
   return clear sharing-setting instructions.
4. Imported content goes through the same size, malware/magic-byte, and
   text-extraction checks as uploaded files.
5. Templates, JS form validation, and routes expose the Google Docs tab cleanly.
"""

from __future__ import annotations

import importlib.util
import io
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import dotenv as _dotenv  # noqa: F401
except ImportError:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None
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
        def __init__(self, text: str = "") -> None:
            self._text = text

        def extract_text(self) -> str:
            return self._text

    class StubPdfReader:
        def __init__(self, stream_or_path) -> None:
            raw = stream_or_path.read() if hasattr(stream_or_path, "read") else b""
            if hasattr(stream_or_path, "seek"):
                stream_or_path.seek(0)
            if not raw.startswith(b"%PDF-"):
                raise PdfReadError("Invalid PDF header")
            self.is_encrypted = b"/Encrypt" in raw
            self._pages = [
                _StubPage(
                    "Alex Rivera\nEducation: B.Tech CS\n"
                    "Skills: Python, Flask, SQL, REST APIs, Docker.\n"
                    "Experience: Built resilient backend systems and tests."
                )
            ]
            self.metadata = {}

        @property
        def pages(self):
            if self.is_encrypted:
                raise FileNotDecryptedError("Encrypted PDF")
            return self._pages

    errors_mod.PyPDFError = PyPDFError
    errors_mod.PdfReadError = PdfReadError
    errors_mod.FileNotDecryptedError = FileNotDecryptedError
    errors_mod.DependencyError = DependencyError
    pypdf2_mod.PdfReader = StubPdfReader
    pypdf2_mod.errors = errors_mod
    sys.modules["PyPDF2"] = pypdf2_mod
    sys.modules["PyPDF2.errors"] = errors_mod

if not _HAS_FLASK and "flask" not in sys.modules:
    flask_stub = types.ModuleType("flask")
    flask_stub.Blueprint = object
    flask_stub.request = None
    flask_stub.jsonify = lambda *a, **kw: None
    flask_stub.flash = lambda *a, **kw: None
    flask_stub.redirect = lambda *a, **kw: None
    flask_stub.url_for = lambda *a, **kw: ""
    flask_stub.make_response = lambda *a, **kw: None
    flask_stub.render_template = lambda *a, **kw: ""
    flask_stub.session = {}
    flask_stub.current_app = None
    sys.modules["flask"] = flask_stub

import config  # noqa: E402
from utils.google_docs_import_service import (  # noqa: E402
    PRIVATE_DOCUMENT_INSTRUCTIONS,
    GoogleDocValidationError,
    InvalidGoogleDocDomainError,
    PrivateGoogleDocumentError,
    _SafeGoogleRedirectHandler,
    import_resume_from_google_url,
    parse_google_doc_share_url,
)


class _DummyReq:
    def __init__(self, url: str) -> None:
        self.full_url = url


class TestGoogleDocsImportService2218(unittest.TestCase):
    def test_parses_google_docs_and_drive_urls_and_rejects_other_domains(self) -> None:
        doc_res = parse_google_doc_share_url(
            "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit?usp=sharing"
        )
        self.assertEqual(doc_res["source_type"], "google_doc")
        self.assertEqual(
            doc_res["export_url"],
            "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/export?format=txt",
        )

        drive_res = parse_google_doc_share_url(
            "https://drive.google.com/file/d/9XyZ_0123456789AbC/view?usp=sharing"
        )
        self.assertEqual(drive_res["source_type"], "google_drive")
        self.assertEqual(
            drive_res["export_url"],
            "https://drive.google.com/uc?export=download&id=9XyZ_0123456789AbC",
        )

        # Reject non-Google domains, spoofed subdomains, HTTP, and local SSRF targets
        for bad_url in (
            "https://evil.example.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
            "https://docs.google.com.evil.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
            "http://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
            "https://127.0.0.1/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
            "https://169.254.169.254/latest/meta-data",
            "ftp://drive.google.com/file/d/9XyZ_0123456789AbC/view",
        ):
            with self.assertRaises(InvalidGoogleDocDomainError, msg=f"Should reject {bad_url}"):
                parse_google_doc_share_url(bad_url)

        # Off-domain HTTP redirect target rejected
        handler = _SafeGoogleRedirectHandler()
        with self.assertRaises(InvalidGoogleDocDomainError):
            handler.redirect_request(
                _DummyReq("https://drive.google.com/uc?export=download&id=9XyZ_0123456789AbC"),
                None,
                302,
                "Found",
                {},
                "https://127.0.0.1/internal-secret",
            )

    def test_private_documents_show_sharing_instructions(self) -> None:
        # 1. HTTP 403 / 401
        with self.assertRaises(PrivateGoogleDocumentError) as ctx_403:
            import_resume_from_google_url(
                "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
                fetcher=lambda url, **kw: (403, {"content-type": "text/plain"}, b"Forbidden"),
            )
        self.assertIn("Anyone with the link", str(ctx_403.exception))

        # 2. Google HTML sign-in / request access page
        html_gate = b"<!DOCTYPE html><html><title>Google Docs</title><body>Sign in - You need access</body></html>"
        with self.assertRaises(PrivateGoogleDocumentError) as ctx_html:
            import_resume_from_google_url(
                "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
                fetcher=lambda url, **kw: (200, {"content-type": "text/html; charset=utf-8"}, html_gate),
            )
        self.assertEqual(str(ctx_html.exception), PRIVATE_DOCUMENT_INSTRUCTIONS)

    def test_public_plain_text_and_pdf_imports_enforce_size_and_security_checks(self) -> None:
        sample_resume = (
            "Aarav Sharma\n"
            "Education: B.Tech Computer Science\n"
            "Skills: Python, SQL, Flask, Docker, Distributed Systems\n"
            "Experience: Software Engineering Intern building scalable backend APIs and tests.\n"
        ).encode("utf-8")

        # 1. Valid plain-text export
        text, fname = import_resume_from_google_url(
            "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
            fetcher=lambda url, **kw: (200, {"content-type": "text/plain; charset=utf-8"}, sample_resume),
        )
        self.assertIn("Python", text)
        self.assertTrue(fname.endswith(".txt"))

        # 2. Oversized payload rejected before processing
        with self.assertRaises(GoogleDocValidationError):
            import_resume_from_google_url(
                "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit",
                fetcher=lambda url, **kw: (200, {"content-type": "text/plain"}, sample_resume * 100),
                max_bytes=200,
            )

        # 3. Corrupted fake PDF header rejected via same validate_pdf_content check
        with self.assertRaises(GoogleDocValidationError):
            import_resume_from_google_url(
                "https://drive.google.com/file/d/9XyZ_0123456789AbC/view",
                fetcher=lambda url, **kw: (200, {"content-type": "application/pdf"}, b"NOT_A_REAL_PDF_FILE"),
            )

        # 4. Malware scan rejection + valid PDF extraction use same upload pipeline
        from utils.malware_scanner import MalwareDetectedError

        with patch("utils.pdf_reader.scan_upload_before_parsing", side_effect=MalwareDetectedError("Malware detected")):
            with self.assertRaises(GoogleDocValidationError) as mal_ctx:
                import_resume_from_google_url(
                    "https://drive.google.com/file/d/9XyZ_0123456789AbC/view",
                    fetcher=lambda url, **kw: (200, {"content-type": "application/pdf"}, b"%PDF-1.4\n1 0 obj\n<<>>\nendobj"),
                )
        self.assertIn("Malware", str(mal_ctx.exception))

        pdf_text, pdf_name = import_resume_from_google_url(
            "https://drive.google.com/file/d/9XyZ_0123456789AbC/view",
            fetcher=lambda url, **kw: (200, {"content-type": "application/pdf"}, b"%PDF-1.4\n1 0 obj\n<<>>\nendobj"),
        )
        self.assertIn("Python", pdf_text)
        self.assertTrue(pdf_name.endswith(".pdf"))

    def test_templates_js_and_common_extractor_wire_google_docs_tab(self) -> None:
        index_html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        common_py = (PROJECT_ROOT / "routes" / "common.py").read_text(encoding="utf-8")
        analysis_js = (PROJECT_ROOT / "static" / "js" / "modules" / "analysis.js").read_text(encoding="utf-8")
        script_js = (PROJECT_ROOT / "static" / "js" / "script.js").read_text(encoding="utf-8")

        self.assertIn('name="google_doc_url"', index_html)
        self.assertIn('id="gdoc-tab"', index_html)
        self.assertIn("import_resume_from_google_url", common_py)
        self.assertIn("googleDocUrlInput", analysis_js)
        self.assertIn("googleDocUrlInput", script_js)


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP Google Docs analyze tests")
class TestGoogleDocsImportHTTP2218(unittest.TestCase):
    def setUp(self) -> None:
        from app import app
        from db.migrations import init_db

        self._tmp_dir = tempfile.TemporaryDirectory()
        self._orig_db_path = config.DATABASE_PATH
        self._db_path = Path(self._tmp_dir.name) / "gdoc_http_test.db"
        config.DATABASE_PATH = str(self._db_path)
        app.config["TESTING"] = True
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["DATABASE_PATH"] = str(self._db_path)
        init_db(str(self._db_path))
        self.client = app.test_client()

    def tearDown(self) -> None:
        config.DATABASE_PATH = self._orig_db_path
        self._tmp_dir.cleanup()

    def test_api_import_and_analyze_pipeline_integration(self) -> None:
        with self.client.session_transaction() as sess:
            sess["user_id"] = "default_student"
            sess["last_activity"] = time.time()

        # Non-Google domain rejected cleanly
        bad_resp = self.client.post(
            "/api/resume/import-google-doc",
            json={"google_doc_url": "https://evil.example.com/resume.pdf"},
        )
        self.assertEqual(bad_resp.status_code, 400)

        sample_text = (
            "Priya Nair\nEducation: B.Tech CS\nSkills: Python, SQL, Django, PostgreSQL\n"
            "Projects: Built placement portal backend in Python and SQL with unit tests."
        )
        with patch(
            "utils.google_docs_import_service.default_google_doc_fetcher",
            return_value=(200, {"content-type": "text/plain"}, sample_text.encode("utf-8")),
        ):
            ok_resp = self.client.post(
                "/api/resume/import-google-doc",
                json={"google_doc_url": "https://docs.google.com/document/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit"},
            )
            self.assertEqual(ok_resp.status_code, 200)
            self.assertTrue(ok_resp.get_json()["success"])


if __name__ == "__main__":
    unittest.main()
