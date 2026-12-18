"""Tests for utils.welcome_page_service."""

import unittest

from utils.welcome_page_service import build_welcome_page_context


class TestWelcomePageService(unittest.TestCase):
    """Unit tests for new-user welcome page context."""

    def test_welcome_page_context_includes_greeting_steps_and_cta(self):
        ctx = build_welcome_page_context("Aarav")
        self.assertEqual(ctx["greeting"], "Welcome, Aarav!")
        self.assertEqual(len(ctx["steps"]), 3)
        self.assertEqual(ctx["primary_cta"]["url"], "/")
        self.assertEqual(ctx["skip_url"], "/dashboard")


if __name__ == "__main__":
    unittest.main()
