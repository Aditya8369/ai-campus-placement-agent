"""Tests for utils.layout_container_config."""

import unittest

from utils.layout_container_config import (
    CENTERED_CONTAINER_CSS,
    get_page_container_config,
)


class TestLayoutContainerConfig(unittest.TestCase):
    """Unit tests for consistent centered layout across pages."""

    def test_centered_css_uses_auto_margins_and_consistent_max_width(self):
        self.assertIn("max-width: 1120px", CENTERED_CONTAINER_CSS)
        self.assertIn("margin-left: auto", CENTERED_CONTAINER_CSS)
        self.assertIn("margin-right: auto", CENTERED_CONTAINER_CSS)

    def test_all_pages_receive_same_centered_container_config(self):
        for page in ("dashboard", "applications", "companies", "interview"):
            cfg = get_page_container_config(page)
            self.assertEqual(cfg["container_class"], "app-page-container")
            self.assertEqual(cfg["max_width_px"], 1120)
            self.assertTrue(cfg["centered"])


if __name__ == "__main__":
    unittest.main()
