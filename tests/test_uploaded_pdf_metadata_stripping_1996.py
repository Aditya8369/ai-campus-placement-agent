import base64
import io
import os
import re
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from reportlab.pdfgen import canvas

from utils.pdf_metadata_service import (
    has_any_pdf_metadata,
    read_pdf_metadata,
    store_cleaned_pdf_copy,
    strip_pdf_metadata,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


def _build_sample_resume_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setAuthor("Priya Sharma")
    c.setTitle("/home/priya/Documents/Resumes/Priya_Resume_Final.pdf")
    c.setSubject("Backend Developer Resume")
    c.setKeywords("Python, Flask, Backend")
    c.setCreator("Microsoft Word 2024")
    c.drawString(72, 740, "Priya Sharma")
    c.drawString(
        72,
        720,
        "Backend Software Engineer experienced in Python, Flask, PostgreSQL, Docker, and REST APIs.",
    )
    c.drawString(
        72,
        700,
        "Built scalable placement microservices and automated CI/CD unit tests for campus recruitment.",
    )
    c.save()
    return buf.getvalue()


class UploadedPdfMetadataStripping1996Tests(unittest.TestCase):
    def test_sample_pdf_metadata_before_and_after_cleaning_and_text_preserved(self):
        raw_pdf = _build_sample_resume_pdf()

        # 1. Inspect metadata BEFORE cleaning
        before_meta = read_pdf_metadata(raw_pdf)
        self.assertTrue(has_any_pdf_metadata(before_meta))
        self.assertEqual(before_meta["author"], "Priya Sharma")
        self.assertEqual(
            before_meta["title"],
            "/home/priya/Documents/Resumes/Priya_Resume_Final.pdf",
        )
        self.assertEqual(before_meta["creator"], "Microsoft Word 2024")
        self.assertEqual(before_meta["subject"], "Backend Developer Resume")
        self.assertIsNotNone(before_meta["producer"])

        with tempfile.TemporaryDirectory() as tmpdir:
            stored_pdf_path = os.path.join(tmpdir, "cleaned_resume.pdf")
            res = store_cleaned_pdf_copy(raw_pdf, stored_pdf_path)

            self.assertTrue(res["stored"], msg=res.get("error"))
            self.assertTrue(res["cleaned"])
            self.assertTrue(os.path.exists(stored_pdf_path))

            # 2. Inspect metadata AFTER cleaning on the stored file
            after_meta = read_pdf_metadata(stored_pdf_path)
            self.assertFalse(
                has_any_pdf_metadata(after_meta),
                msg=f"Expected all metadata cleared, found: {after_meta}",
            )
            for field in (
                "author",
                "title",
                "subject",
                "keywords",
                "creator",
                "producer",
                "creation_date",
                "mod_date",
            ):
                self.assertIsNone(after_meta.get(field), msg=f"Field {field} not cleared")

            cleaned_bytes = Path(stored_pdf_path).read_bytes()
            self.assertNotIn(b"Microsoft Word 2024", cleaned_bytes)
            self.assertNotIn(b"/home/priya/Documents/Resumes/", cleaned_bytes)
            self.assertNotIn(b"Backend Developer Resume", cleaned_bytes)

            # 3. Verify page content / extractable text is unaffected
            stream_re = re.compile(rb"stream\r?\n(.*?)\r?\n?endstream", re.DOTALL)
            before_streams = stream_re.findall(raw_pdf)
            after_streams = stream_re.findall(cleaned_bytes)
            self.assertEqual(len(before_streams), len(after_streams))
            self.assertGreater(len(after_streams), 0)
            self.assertEqual(before_streams, after_streams)

            decoded_content = zlib.decompress(
                base64.a85decode(after_streams[0].strip().removesuffix(b"~>"), adobe=False)
            )
            self.assertIn(b"Priya Sharma", decoded_content)
            self.assertIn(
                b"Backend Software Engineer experienced in Python, Flask, PostgreSQL",
                decoded_content,
            )

            try:
                from utils.pdf_reader import extract_text_from_pdf

                before_text = extract_text_from_pdf(io.BytesIO(raw_pdf))
                after_text = extract_text_from_pdf(stored_pdf_path)
                self.assertEqual(before_text, after_text)
            except ImportError:
                # PyPDF2 is optional in minimal offline env; strip_pdf_metadata stream verified above
                pass

    def test_when_cleaning_fails_file_is_not_stored_on_disk(self):
        raw_pdf = _build_sample_resume_pdf()
        with tempfile.TemporaryDirectory() as tmpdir:
            dest_path = os.path.join(tmpdir, "should_not_exist.pdf")
            with mock.patch(
                "utils.pdf_metadata_service.strip_pdf_metadata",
                side_effect=RuntimeError("Simulated metadata clean failure"),
            ):
                res = store_cleaned_pdf_copy(raw_pdf, dest_path)

            self.assertFalse(res["stored"])
            self.assertFalse(res["cleaned"])
            self.assertIn("Simulated metadata clean failure", res["error"])
            self.assertFalse(os.path.exists(dest_path))

    def test_upload_routes_extract_in_memory_before_storing_cleaned_copy(self):
        common_src = (REPO_ROOT / "routes" / "common.py").read_text(encoding="utf-8")
        analysis_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        reader_src = (REPO_ROOT / "utils" / "pdf_reader.py").read_text(encoding="utf-8")

        self.assertIn("store_cleaned_pdf_copy", common_src)
        self.assertIn("extract_text_from_file(\n                    io.BytesIO(raw_bytes)", common_src)
        self.assertIn("store_cleaned_pdf_copy", analysis_src)
        self.assertIn("io.BytesIO", reader_src)


if __name__ == "__main__":
    unittest.main()
