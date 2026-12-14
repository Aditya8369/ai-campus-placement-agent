"""Tests for utils.pdf_encryption_guard."""

import unittest

from utils.pdf_encryption_guard import (
    PDFEncryptionCheckResult,
    check_pdf_encryption_status,
    is_pdf_bytes_encrypted,
)


class TestPDFEncryptionGuard(unittest.TestCase):
    """Unit tests for password-protected PDF detection."""

    def test_detects_encrypt_marker_in_raw_pdf_bytes(self):
        fake_encrypted_pdf = b"%PDF-1.7\n1 0 obj\n<< /Filter /Standard /Encrypt 2 0 R >>\nendobj"
        self.assertTrue(is_pdf_bytes_encrypted(fake_encrypted_pdf))
        result = check_pdf_encryption_status(pdf_bytes=fake_encrypted_pdf)
        self.assertIsInstance(result, PDFEncryptionCheckResult)
        self.assertTrue(result.is_encrypted)
        self.assertFalse(result.can_extract)
        self.assertEqual(result.http_status, 422)
        self.assertEqual(result.error_code, "pdf_password_protected")
        self.assertIn("unlocked PDF or a DOCX", result.message)

    def test_detects_encryption_from_reader_flag_or_exception(self):
        res_flag = check_pdf_encryption_status(reader_is_encrypted=True)
        self.assertTrue(res_flag.is_encrypted)
        self.assertFalse(res_flag.can_extract)

        res_exc = check_pdf_encryption_status(exception_message="File has not been decrypted")
        self.assertTrue(res_exc.is_encrypted)
        self.assertEqual(res_exc.to_dict()["error_code"], "pdf_password_protected")

    def test_unencrypted_pdf_is_allowed(self):
        normal_pdf = b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj"
        self.assertFalse(is_pdf_bytes_encrypted(normal_pdf))
        result = check_pdf_encryption_status(pdf_bytes=normal_pdf)
        self.assertFalse(result.is_encrypted)
        self.assertTrue(result.can_extract)
        self.assertEqual(result.http_status, 200)


if __name__ == "__main__":
    unittest.main()
