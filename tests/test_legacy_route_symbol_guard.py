"""Tests for utils.legacy_route_symbol_guard."""

import unittest

from utils.legacy_route_symbol_guard import find_undefined_names_in_source


class TestLegacyRouteSymbolGuard(unittest.TestCase):
    """Unit tests for detecting undefined symbols in route handlers."""

    def test_detects_undefined_symbol_and_passes_clean_handler(self):
        bad_code = "def handler():\n    return missing_helper()\n"
        self.assertEqual(find_undefined_names_in_source(bad_code), ["missing_helper"])

        clean_code = "def helper():\n    return 1\ndef handler():\n    return helper()\n"
        self.assertEqual(find_undefined_names_in_source(clean_code), [])


if __name__ == "__main__":
    unittest.main()
