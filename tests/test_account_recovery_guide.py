"""Tests for utils.account_recovery_guide."""

import unittest

from utils.account_recovery_guide import get_account_recovery_instructions


class TestAccountRecoveryGuide(unittest.TestCase):
    """Unit tests for account recovery instructions."""

    def test_recovery_instructions_adapt_to_backup_code_availability(self):
        with_codes = get_account_recovery_instructions(has_backup_codes=True)
        without_codes = get_account_recovery_instructions(has_backup_codes=False)
        self.assertTrue(any("recovery codes" in s for s in with_codes["steps"]))
        self.assertTrue(any("administrator" in s for s in without_codes["steps"]))


if __name__ == "__main__":
    unittest.main()
