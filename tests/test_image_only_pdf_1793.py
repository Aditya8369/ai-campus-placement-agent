import importlib
import importlib.util
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import MagicMock, patch

from utils.llm_provider import GeminiHostedProvider, LLMProviderError


HAS_PYPDF2 = importlib.util.find_spec("PyPDF2") is not None
HAS_DOTENV = importlib.util.find_spec("dotenv") is not None

EXPECTED_PHRASE = "this pdf looks like an image; please export a text-based pdf or paste the text."


def _build_minimal_pdf(content_stream: bytes, include_image_xobject: bool = False) -> bytes:
    """Constructs a minimal valid %PDF-1.4 binary with optional Image XObject."""
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    ]
    if include_image_xobject:
        objects.append(
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /XObject << /Im1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n"
        )
    else:
        objects.append(
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n"
        )
    objects.append(
        f"4 0 obj\n<< /Length {len(content_stream)} >>\nstream\n".encode("ascii")
        + content_stream
        + b"\nendstream\nendobj\n"
    )
    if include_image_xobject:
        img_data = b"\x00\x00\x00\xff\xff\xff"
        objects.append(
            f"5 0 obj\n<< /Type /XObject /Subtype /Image /Width 2 /Height 1 "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Length {len(img_data)} >>\nstream\n".encode("ascii")
            + img_data
            + b"\nendstream\nendobj\n"
        )
    else:
        objects.append(
            b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def _image_only_pdf_bytes() -> bytes:
    return _build_minimal_pdf(b"q 100 0 0 100 50 650 cm /Im1 Do Q", include_image_xobject=True)


def _normal_text_pdf_bytes() -> bytes:
    resume_line = (
        "Alex Rivera - Software Engineer | Python Flask PostgreSQL Docker Kubernetes AWS | "
        "Built scalable microservices handling 5000 requests per second | B.Tech Computer Science 2024"
    )
    stream = f"BT /F1 11 Tf 40 720 Td ({resume_line}) Tj ET".encode("ascii")
    return _build_minimal_pdf(stream, include_image_xobject=False)


def _import_pdf_reader_with_optional_stubs():
    """Imports utils.pdf_reader using real PyPDF2/dotenv when available or local stubs otherwise."""
    added = []
    if not HAS_DOTENV:
        sys.modules["dotenv"] = types.SimpleNamespace(load_dotenv=lambda: None)
        added.append("dotenv")
    if not HAS_PYPDF2:
        class _FakePdfReadError(Exception):
            pass

        class _FakePage:
            def __init__(self, text: str):
                self._text = text

            def extract_text(self):
                return self._text

        class _FakePdfReader:
            def __init__(self, src):
                raw = src.read() if hasattr(src, "read") else pathlib.Path(src).read_bytes()
                self.is_encrypted = False
                if b"/Subtype /Image" in raw and b"Tj" not in raw:
                    self.pages = [_FakePage("")]
                else:
                    import re
                    matches = re.findall(rb"\(([^)]+)\)\s*Tj", raw)
                    decoded = " ".join(m.decode("latin1") for m in matches)
                    self.pages = [_FakePage(decoded)]

        fake_errors = types.SimpleNamespace(
            PdfReadError=_FakePdfReadError,
            DependencyError=(),
            FileNotDecryptedError=(),
        )
        fake_pypdf2 = types.SimpleNamespace(PdfReader=_FakePdfReader, errors=fake_errors)
        sys.modules["PyPDF2"] = fake_pypdf2
        sys.modules["PyPDF2.errors"] = fake_errors
        added.extend(["PyPDF2", "PyPDF2.errors"])

    import utils.pdf_reader as pdf_reader
    return importlib.reload(pdf_reader), added


class ImageOnlyPDFGuardIssue1793Tests(unittest.TestCase):
    def setUp(self):
        self.pdf_reader, self._added_stubs = _import_pdf_reader_with_optional_stubs()
        self.tmpdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmpdir.cleanup()
        for mod in self._added_stubs:
            sys.modules.pop(mod, None)

    def test_image_only_sample_pdf_rejected_with_exact_message(self):
        img_pdf_path = pathlib.Path(self.tmpdir.name) / "scanned_image_only.pdf"
        img_bytes = _image_only_pdf_bytes()
        img_pdf_path.write_bytes(img_bytes)

        with patch.object(self.pdf_reader.config, "ENABLE_OCR_FALLBACK", False, create=True):
            with self.assertRaises(self.pdf_reader.ScannedPDFError) as ctx_path:
                self.pdf_reader.extract_text_from_pdf(str(img_pdf_path))
        self.assertIn(EXPECTED_PHRASE, str(ctx_path.exception).lower())

        with self.assertRaises(self.pdf_reader.ResumeExtractionError) as ctx_bytes:
            self.pdf_reader.extract_text_from_pdf_bytes(img_bytes)
        self.assertIn(EXPECTED_PHRASE, ctx_bytes.exception.message.lower())

    def test_short_below_min_pdf_rejected(self):
        tiny_stream = b"BT /F1 11 Tf 40 720 Td (Too short) Tj ET"
        tiny_pdf_bytes = _build_minimal_pdf(tiny_stream, include_image_xobject=False)
        tiny_path = pathlib.Path(self.tmpdir.name) / "too_short.pdf"
        tiny_path.write_bytes(tiny_pdf_bytes)

        with patch.object(self.pdf_reader.config, "ENABLE_OCR_FALLBACK", False, create=True):
            with patch.object(self.pdf_reader.config, "MIN_PDF_TEXT_CHARS", 100, create=True):
                with self.assertRaises(self.pdf_reader.ScannedPDFError) as ctx:
                    self.pdf_reader.extract_text_from_pdf(str(tiny_path))
        self.assertIn(EXPECTED_PHRASE, str(ctx.exception).lower())

    def test_normal_text_pdf_extracts_cleanly(self):
        normal_path = pathlib.Path(self.tmpdir.name) / "normal_resume.pdf"
        normal_bytes = _normal_text_pdf_bytes()
        normal_path.write_bytes(normal_bytes)

        extracted_path = self.pdf_reader.extract_text_from_pdf(str(normal_path))
        extracted_bytes = self.pdf_reader.extract_text_from_pdf_bytes(normal_bytes)
        self.assertIn("Alex Rivera", extracted_path)
        self.assertGreaterEqual(len(extracted_path), 100)
        self.assertIn("Alex Rivera", extracted_bytes)

    def test_no_empty_prompt_sent_to_gemini(self):
        # 1. GeminiHostedProvider rejects empty/whitespace prompt before importing or calling genai
        provider = GeminiHostedProvider(api_key="synthetic-test-key")
        mock_genai = MagicMock()
        with patch.dict(sys.modules, {"google": types.SimpleNamespace(genai=mock_genai), "google.genai": mock_genai}):
            for bad_prompt in ("", "   \n\t  "):
                with self.assertRaises(LLMProviderError):
                    provider.generate_raw(system_instruction="sys", prompt=bad_prompt)
        mock_genai.Client.assert_not_called()

        # 2. utils.gemini rejects empty prompts via AIBadRequestError without calling provider service
        added_dotenv = False
        if not HAS_DOTENV:
            sys.modules["dotenv"] = types.SimpleNamespace(load_dotenv=lambda: None)
            added_dotenv = True
        try:
            import utils.gemini as gem
            with patch("utils.gemini._llm_generate_json") as mock_json, patch(
                "utils.gemini._llm_generate_text"
            ) as mock_text:
                with self.assertRaises(gem.AIBadRequestError):
                    gem.generate_json_response("sys", "")
                with self.assertRaises(gem.AIBadRequestError):
                    gem.generate_text_response("sys", "   ")
                mock_json.assert_not_called()
                mock_text.assert_not_called()

            # 3. CoordinatorAgent rejects empty resume_text before building prompt or calling Gemini
            from agents.coordinator import CoordinatorAgent
            coord = CoordinatorAgent()
            with patch("agents.coordinator.generate_json_response") as mock_coord_json, patch(
                "agents.coordinator.generate_structured_json"
            ) as mock_coord_struct:
                with self.assertRaises(ValueError) as ctx_analyze:
                    coord.analyze(resume_text="   ")
                self.assertIn(EXPECTED_PHRASE, str(ctx_analyze.exception).lower())
                with self.assertRaises(ValueError) as ctx_run:
                    coord.run(user_id="stu-1", resume_text="")
                self.assertIn(EXPECTED_PHRASE, str(ctx_run.exception).lower())
                mock_coord_json.assert_not_called()
                mock_coord_struct.assert_not_called()
        finally:
            if added_dotenv:
                sys.modules.pop("dotenv", None)


if __name__ == "__main__":
    unittest.main()
