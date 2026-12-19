"""Tests for utils.extension_jd_guard."""

import unittest

from utils.extension_jd_guard import prepare_extension_jd_payload


class TestExtensionJDGuard(unittest.TestCase):
    """Unit tests for browser-extension long JD and scripting error handling."""

    def test_handles_scripting_error_and_truncates_long_jd(self):
        err = prepare_extension_jd_payload("", scripting_error="Permission denied")
        self.assertFalse(err["ok"])
        self.assertIn("Permission denied", err["error"])

        long_res = prepare_extension_jd_payload("a" * 9000, max_chars=8000)
        self.assertTrue(long_res["ok"])
        self.assertTrue(long_res["was_truncated"])
        self.assertEqual(len(long_res["text"]), 8000)


if __name__ == "__main__":
    unittest.main()
