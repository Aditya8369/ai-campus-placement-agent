"""Tests for utils.account_deletion_confirmation."""

import unittest

from utils.account_deletion_confirmation import (
    REQUIRED_CONFIRMATION_PHRASE,
    validate_account_deletion_confirmation,
)


class TestAccountDeletionConfirmation(unittest.TestCase):
    """Unit tests for account deletion confirmation."""

    def test_requires_acknowledgement_and_exact_phrase(self):
        no_ack = validate_account_deletion_confirmation(REQUIRED_CONFIRMATION_PHRASE, False)
        self.assertFalse(no_ack["confirmed"])

        wrong_phrase = validate_account_deletion_confirmation("delete", True)
        self.assertFalse(wrong_phrase["confirmed"])

        ok = validate_account_deletion_confirmation(REQUIRED_CONFIRMATION_PHRASE, True)
        self.assertTrue(ok["confirmed"])


if __name__ == "__main__":
    unittest.main()
