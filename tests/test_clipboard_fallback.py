"""Tests for utils.clipboard_fallback."""

import unittest

from utils.clipboard_fallback import ClipboardCopyOutcome, resolve_clipboard_copy_outcome


class TestClipboardFallback(unittest.TestCase):
    """Unit tests for clipboard copy success and blocked-permission fallback."""

    def test_successful_copy_confirms_without_fallback(self):
        outcome = resolve_clipboard_copy_outcome("Hello", clipboard_succeeded=True)
        self.assertIsInstance(outcome, ClipboardCopyOutcome)
        self.assertTrue(outcome.copied)
        self.assertFalse(outcome.fallback_required)
        self.assertEqual(outcome.status_message, "Copied to clipboard.")

    def test_blocked_clipboard_returns_manual_selection_fallback(self):
        outcome = resolve_clipboard_copy_outcome(
            "Sample pitch", clipboard_succeeded=False, permission_denied=True
        )
        self.assertFalse(outcome.copied)
        self.assertTrue(outcome.fallback_required)
        self.assertIn("blocked", outcome.status_message.lower())
        self.assertIn("Ctrl+C", outcome.fallback_instruction)
        self.assertEqual(outcome.selectable_text, "Sample pitch")


if __name__ == "__main__":
    unittest.main()
