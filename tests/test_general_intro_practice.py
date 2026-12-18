"""Tests for utils.general_intro_practice."""

import unittest

from utils.general_intro_practice import IntroPracticeContext, build_intro_practice_context


class TestGeneralIntroPractice(unittest.TestCase):
    """Unit tests for general (no-company) introduction practice mode."""

    def test_no_company_uses_general_mode_and_hides_company_tips(self):
        ctx = build_intro_practice_context(target_role="Backend Engineer", target_company="")
        self.assertIsInstance(ctx, IntroPracticeContext)
        self.assertEqual(ctx.mode, "general")
        self.assertIsNone(ctx.target_company)
        self.assertFalse(ctx.show_company_tips)
        self.assertIn("General Advice", ctx.advice_scope_label)

    def test_company_provided_enables_company_specific_mode(self):
        ctx = build_intro_practice_context(target_role="SDE", target_company="Acme")
        self.assertEqual(ctx.mode, "company_specific")
        self.assertEqual(ctx.target_company, "Acme")
        self.assertTrue(ctx.show_company_tips)


if __name__ == "__main__":
    unittest.main()
