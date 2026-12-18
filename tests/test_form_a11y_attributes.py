"""Tests for utils.form_a11y_attributes."""

import unittest

from utils.form_a11y_attributes import build_accessible_field_attributes


class TestFormA11yAttributes(unittest.TestCase):
    """Unit tests for associating form instructions and errors for screen readers."""

    def test_field_with_instruction_and_error_sets_describedby_and_invalid(self):
        attrs = build_accessible_field_attributes("resume-input", has_instruction=True, error_message="Required")
        self.assertEqual(attrs["aria-describedby"], "resume-input-hint resume-input-error")
        self.assertEqual(attrs["aria-invalid"], "true")
        self.assertEqual(attrs["aria-errormessage"], "resume-input-error")

    def test_valid_field_with_instruction_only_sets_hint_and_valid_state(self):
        attrs = build_accessible_field_attributes("role-input", has_instruction=True, error_message=None)
        self.assertEqual(attrs["aria-describedby"], "role-input-hint")
        self.assertEqual(attrs["aria-invalid"], "false")
        self.assertNotIn("aria-errormessage", attrs)


if __name__ == "__main__":
    unittest.main()
