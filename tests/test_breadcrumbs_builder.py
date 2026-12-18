"""Tests for utils.breadcrumbs_builder."""

import unittest

from utils.breadcrumbs_builder import build_breadcrumbs


class TestBreadcrumbsBuilder(unittest.TestCase):
    """Unit tests for inner-page breadcrumbs."""

    def test_build_breadcrumbs_with_parent_and_current_page(self):
        trail = build_breadcrumbs("Acme Corp", parent_label="Companies", parent_url="/companies")
        self.assertEqual(len(trail), 3)
        self.assertEqual(trail[0]["label"], "Home")
        self.assertEqual(trail[1]["url"], "/companies")
        self.assertTrue(trail[2]["is_current"])
        self.assertIsNone(trail[2]["url"])


if __name__ == "__main__":
    unittest.main()
