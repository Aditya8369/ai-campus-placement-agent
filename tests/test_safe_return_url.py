"""Tests for utils.safe_return_url."""

import unittest

from utils.safe_return_url import is_safe_local_return_url, resolve_post_renewal_redirect


class TestSafeReturnUrl(unittest.TestCase):
    """Unit tests for safe return-URL restoration after session renewal."""

    def test_valid_local_paths_are_preserved(self):
        self.assertTrue(is_safe_local_return_url("/applications?stage=interview"))
        self.assertEqual(
            resolve_post_renewal_redirect("/applications?stage=interview"),
            "/applications?stage=interview",
        )

    def test_external_and_protocol_relative_urls_are_rejected(self):
        for unsafe in ("https://evil.example.com/phish", "//evil.com", "\\\\evil\\share", "javascript:alert(1)", ""):
            self.assertFalse(is_safe_local_return_url(unsafe))
            self.assertEqual(resolve_post_renewal_redirect(unsafe), "/dashboard")


if __name__ == "__main__":
    unittest.main()
