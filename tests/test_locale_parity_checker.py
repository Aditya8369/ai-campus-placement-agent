"""Tests for utils.locale_parity_checker."""

import unittest

from utils.locale_parity_checker import check_locale_key_parity


class TestLocaleParityChecker(unittest.TestCase):
    """Unit tests for locale key parity and missing translation reporting."""

    def test_reports_missing_keys_per_locale(self):
        base = {"nav.home": "Home", "nav.dashboard": "Dashboard"}
        targets = {
            "hi": {"nav.home": "होम"},
            "ta": {"nav.home": "முகப்பு", "nav.dashboard": "டாஷ்போர்டு"},
        }
        missing = check_locale_key_parity(base, targets)
        self.assertEqual(missing, {"hi": ["nav.dashboard"]})


if __name__ == "__main__":
    unittest.main()
