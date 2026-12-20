"""
Tests for Issue #2317: Global Logging Redaction Filter, Header/Query Masking,
Single Filter Installation, and Length-Only Resume Logging.
"""

import io
import logging
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        _mod = types.ModuleType("dotenv")
        _mod.load_dotenv = lambda *a, **k: False
        sys.modules["dotenv"] = _mod

import utils.logger as app_logger  # noqa: E402
from utils.logger_config import (  # noqa: E402
    SensitiveDataRedactionFilter,
    StandardTextFormatter,
    clear_sensitive_texts,
    configure_logging,
    format_resume_log_metadata,
    install_redaction_filter,
    redact_text,
    register_sensitive_text,
    sanitize_headers_for_log,
    sanitize_query_string_for_log,
    sanitize_request_for_log,
)


class TestLoggingRedactionAndFilter2317(unittest.TestCase):
    def setUp(self) -> None:
        clear_sensitive_texts()
        self._tmp = tempfile.TemporaryDirectory()
        self._stream = io.StringIO()
        configure_logging(log_level="DEBUG", log_format="text")
        root = logging.getLogger()
        for handler in root.handlers:
            if isinstance(handler, logging.StreamHandler) and not isinstance(handler, logging.FileHandler):
                handler.stream = self._stream

    def tearDown(self) -> None:
        clear_sensitive_texts()
        for handler in list(logging.getLogger().handlers):
            if isinstance(handler, logging.FileHandler):
                handler.close()
                logging.getLogger().removeHandler(handler)
        self._tmp.cleanup()

    def test_filter_installed_once_across_all_handlers(self) -> None:
        file_log_path = str(Path(self._tmp.name) / "app.log")
        file_handler = logging.FileHandler(file_log_path, encoding="utf-8")
        file_handler.setFormatter(StandardTextFormatter())

        child_buf = io.StringIO()
        child_handler = logging.StreamHandler(child_buf)
        child_logger = logging.getLogger("tests.child_isolated_2317")
        child_logger.propagate = False
        child_logger.addHandler(child_handler)

        logging.getLogger().addHandler(file_handler)
        try:
            newly_installed_first = install_redaction_filter()
            newly_installed_second = install_redaction_filter()
            configure_logging(log_level="INFO", log_format="text")
            newly_installed_third = install_redaction_filter()

            self.assertGreaterEqual(newly_installed_first, 2)
            self.assertEqual(newly_installed_second, 0)
            self.assertEqual(newly_installed_third, 0)

            for handler in (file_handler, child_handler, *logging.getLogger().handlers):
                redaction_filters = [
                    flt for flt in handler.filters if isinstance(flt, SensitiveDataRedactionFilter)
                ]
                self.assertEqual(len(redaction_filters), 1)
        finally:
            child_logger.removeHandler(child_handler)
            logging.getLogger().removeHandler(file_handler)
            file_handler.close()

    def test_masks_api_keys_emails_phones_and_exceptions_in_all_handlers(self) -> None:
        file_log_path = str(Path(self._tmp.name) / "audit.log")
        file_handler = logging.FileHandler(file_log_path, encoding="utf-8")
        file_handler.setFormatter(StandardTextFormatter())
        logging.getLogger().addHandler(file_handler)
        install_redaction_filter()

        gemini_key = "AIzaSyTestGeminiSecretKey1234567890ABCDEFG"
        openai_key = "sk-proj-TestOpenAISecretToken9876543210"
        email = "candidate.priya@college.edu"
        phone = "+91 9876543210"

        test_logger = logging.getLogger("tests.redaction_handlers")
        try:
            test_logger.error(
                "Gemini failed for %s (%s) with key=%s and %s",
                email,
                phone,
                gemini_key,
                openai_key,
            )
            try:
                raise RuntimeError(f"Upstream 401 with {gemini_key} for {email} at {phone}")
            except RuntimeError:
                test_logger.exception("Unhandled exception while calling AI endpoint")
        finally:
            file_handler.flush()
            logging.getLogger().removeHandler(file_handler)
            file_handler.close()

        console_out = self._stream.getvalue()
        file_out = Path(file_log_path).read_text(encoding="utf-8")

        for output in (console_out, file_out):
            self.assertNotIn(gemini_key, output)
            self.assertNotIn(openai_key, output)
            self.assertNotIn(email, output)
            self.assertNotIn("9876543210", output)
            self.assertIn("[REDACTED_API_KEY]", output)
            self.assertIn("[REDACTED_EMAIL]", output)
            self.assertIn("[REDACTED_PHONE]", output)

    def test_request_headers_and_query_strings_masked_before_logging(self) -> None:
        raw_headers = {
            "Authorization": "Bearer super_secret_jwt_token_1234567890",
            "Cookie": "session=abc123privatecookie",
            "X-Goog-Api-Key": "AIzaSyHeaderGeminiSecret9876543210ABCD",
            "X-Admin-Key": "admin-master-secret",
            "From": "student@campus.edu",
            "Content-Type": "application/json",
        }
        masked_headers = sanitize_headers_for_log(raw_headers)
        self.assertEqual(masked_headers["Authorization"], "[REDACTED_HEADER]")
        self.assertEqual(masked_headers["Cookie"], "[REDACTED_HEADER]")
        self.assertEqual(masked_headers["X-Goog-Api-Key"], "[REDACTED_HEADER]")
        self.assertEqual(masked_headers["X-Admin-Key"], "[REDACTED_HEADER]")
        self.assertEqual(masked_headers["From"], "[REDACTED_EMAIL]")
        self.assertEqual(masked_headers["Content-Type"], "application/json")

        raw_url = "https://generativelanguage.googleapis.com/v1/models?key=AIzaSyUrlSecret1234567890ABCDEF&student=bob@example.com&next=/dashboard"
        masked_url = sanitize_query_string_for_log(raw_url)
        self.assertNotIn("AIzaSyUrlSecret", masked_url)
        self.assertNotIn("bob@example.com", masked_url)
        self.assertNotIn("/dashboard", masked_url)
        self.assertIn("key=[REDACTED_API_KEY]", masked_url)
        self.assertIn("student=[REDACTED]", masked_url)
        self.assertIn("next=[REDACTED]", masked_url)

        fake_req = SimpleNamespace(
            method="GET",
            path="/analyze",
            query_string=b"token=tok_secret_abc&email=user@example.com&page=2",
            headers=raw_headers,
        )
        safe_req = sanitize_request_for_log(fake_req)
        self.assertIn("token=[REDACTED_API_KEY]", safe_req["query"])
        self.assertNotIn("tok_secret_abc", safe_req["query"])
        self.assertNotIn("user@example.com", safe_req["query"])
        self.assertEqual(safe_req["headers"]["Cookie"], "[REDACTED_HEADER]")

        # Also verify inline log messages with URL query strings & headers are scrubbed
        test_logger = logging.getLogger("tests.request_masking")
        test_logger.warning(
            "Request failed GET /callback?code=oauth_secret_999&state=xyz "
            "Authorization: Bearer inline_bearer_secret_12345 Cookie: session=xyz"
        )
        app_logger_msg = app_logger.redact_sensitive_text(
            "GET https://api.example.com/v1?token=secret_tok_99 Authorization: Bearer secret_hdr_token_99"
        )
        self.assertNotIn("secret_tok_99", app_logger_msg)
        self.assertNotIn("secret_hdr_token_99", app_logger_msg)

        out = self._stream.getvalue()
        self.assertNotIn("oauth_secret_999", out)
        self.assertNotIn("inline_bearer_secret_12345", out)
        self.assertNotIn("session=xyz", out)

    def test_resume_text_never_logged_beyond_length_and_char_count(self) -> None:
        sample_resume = (
            "Candidate Profile: Vikram Patel | Software Engineer\n"
            "Education: B.Tech Computer Engineering, IIT Madras (CGPA 9.2)\n"
            "Work Experience: Distributed Storage Intern building Raft consensus replicas in Go.\n"
            "Technical Skills: Python, Flask, Go, PostgreSQL, Kubernetes, Terraform.\n"
            "Projects: Built high-throughput telemetry pipeline processing 50k events/sec."
        )
        expected_chars = len(sample_resume)
        meta = format_resume_log_metadata(sample_resume)
        self.assertNotIn("Vikram Patel", meta)
        self.assertIn(f"len={expected_chars}", meta)
        self.assertIn(f"chars={expected_chars}", meta)

        register_sensitive_text(sample_resume)
        middle_fragment = "Distributed Storage Intern building Raft consensus replicas"

        test_logger = logging.getLogger("tests.resume_bounds")
        test_logger.error("Parser debug excerpt: %s", middle_fragment)
        test_logger.info("Payload resume_text='%s'", sample_resume)
        test_logger.info("Dict payload %(resume)s", {"resume": sample_resume})

        heuristic_clean = redact_text(sample_resume)
        self.assertNotIn("Vikram Patel", heuristic_clean)
        self.assertNotIn("Raft consensus", heuristic_clean)
        self.assertIn(f"chars={expected_chars}", heuristic_clean)

        out = self._stream.getvalue()
        self.assertNotIn("Vikram Patel", out)
        self.assertNotIn("Raft consensus", out)
        self.assertNotIn("telemetry pipeline", out)
        self.assertIn(f"chars={expected_chars}", out)


if __name__ == "__main__":
    unittest.main()
