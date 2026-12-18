"""Tests for utils.homepage_nav_links."""

import unittest

from utils.homepage_nav_links import get_homepage_nav_links


class TestHomepageNavLinks(unittest.TestCase):
    """Unit tests for homepage navigation links."""

    def test_authenticated_homepage_includes_all_core_workflows(self):
        links = get_homepage_nav_links(is_authenticated=True)
        labels = [item["label"] for item in links]
        for expected in ("Resume Analyzer", "Dashboard", "Applications", "Companies", "Mock Interview", "Coding Practice"):
            self.assertIn(expected, labels)

    def test_guest_homepage_also_includes_sign_in(self):
        links = get_homepage_nav_links(is_authenticated=False)
        urls = [item["url"] for item in links]
        self.assertIn("/login", urls)


if __name__ == "__main__":
    unittest.main()
