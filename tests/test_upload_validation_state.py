"""Tests for utils.upload_validation_state."""

import unittest

from utils.upload_validation_state import UploadValidationState


class TestUploadValidationState(unittest.TestCase):
    """Unit tests for preventing stale file validation status on replacement."""

    def test_replacing_file_resets_previous_errors_and_rejects_stale_result(self):
        state = UploadValidationState()
        token1 = state.reset_for_new_file("bad_resume.exe", 1024)
        self.assertTrue(state.apply_validation_result(token1, is_valid=False, errors=["Unsupported file type."]))
        self.assertEqual(state.status, "invalid")
        self.assertEqual(state.errors, ["Unsupported file type."])

        token2 = state.reset_for_new_file("good_resume.pdf", 20480)
        self.assertEqual(state.status, "validating")
        self.assertEqual(state.errors, [])
        self.assertEqual(state.filename, "good_resume.pdf")

        # Stale async result from token1 must be ignored
        self.assertFalse(state.apply_validation_result(token1, is_valid=False, errors=["Old error"]))
        self.assertEqual(state.status, "validating")
        self.assertEqual(state.errors, [])

        # Current result from token2 is applied
        self.assertTrue(state.apply_validation_result(token2, is_valid=True))
        self.assertEqual(state.status, "valid")

    def test_clear_resets_state_to_idle(self):
        state = UploadValidationState()
        token = state.reset_for_new_file("resume.pdf", 5000)
        state.apply_validation_result(token, is_valid=True, warnings=["Large file"])
        state.clear()
        self.assertEqual(state.status, "idle")
        self.assertIsNone(state.filename)
        self.assertEqual(state.warnings, [])


if __name__ == "__main__":
    unittest.main()
