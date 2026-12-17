"""Tests for utils.demo_to_account_flow."""

import unittest

from utils.demo_to_account_flow import build_demo_signup_redirect


class TestDemoToAccountFlow(unittest.TestCase):
    """Unit tests for demo-to-account conversion flow."""

    def test_signup_redirect_preserves_role_and_company_from_demo(self):
        url = build_demo_signup_redirect("Backend Engineer", "Acme")
        self.assertIn("/register?", url)
        self.assertIn("from=demo", url)
        self.assertIn("role=Backend+Engineer", url)
        self.assertIn("company=Acme", url)


if __name__ == "__main__":
    unittest.main()
