"""Tests for utils.upload_size_validator."""

import unittest

from utils.upload_size_validator import (
    DEFAULT_MAX_UPLOAD_BYTES,
    UploadSizeValidationResult,
    format_file_size,
    validate_upload_size,
)


class TestUploadSizeValidator(unittest.TestCase):
    """Unit tests for resume upload size limit validation."""

    def test_valid_file_within_limit_is_allowed(self):
        result = validate_upload_size(512 * 1024, max_size_bytes=DEFAULT_MAX_UPLOAD_BYTES, filename="cv.pdf")
        self.assertIsInstance(result, UploadSizeValidationResult)
        self.assertTrue(result.allowed)
        self.assertEqual(result.http_status, 200)
        self.assertEqual(result.error_code, "")

    def test_oversized_file_rejected_with_413_and_limit_details(self):
        limit = 5 * 1024 * 1024
        oversized = 7 * 1024 * 1024
        result = validate_upload_size(oversized, max_size_bytes=limit, filename="portfolio_resume.pdf")
        self.assertFalse(result.allowed)
        self.assertEqual(result.http_status, 413)
        self.assertEqual(result.error_code, "file_too_large")
        self.assertIn("5 MB", result.message)
        self.assertIn("7 MB", result.message)
        self.assertIn("Compress", result.suggestion)

    def test_empty_file_rejected_with_400(self):
        result = validate_upload_size(0)
        self.assertFalse(result.allowed)
        self.assertEqual(result.http_status, 400)
        self.assertEqual(result.error_code, "empty_file")

    def test_negative_or_none_size_rejected_with_400(self):
        result = validate_upload_size(None)
        self.assertFalse(result.allowed)
        self.assertEqual(result.http_status, 400)
        self.assertEqual(result.error_code, "invalid_file_size")

    def test_non_positive_limit_raises_value_error(self):
        with self.assertRaises(ValueError):
            validate_upload_size(1024, max_size_bytes=0)

    def test_format_file_size_formats_bytes_kb_and_mb(self):
        self.assertEqual(format_file_size(500), "500 bytes")
        self.assertEqual(format_file_size(2048), "2 KB")
        self.assertEqual(format_file_size(5 * 1024 * 1024), "5 MB")


if __name__ == "__main__":
    unittest.main()
