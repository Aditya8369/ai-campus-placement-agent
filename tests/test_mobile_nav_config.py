"""Tests for utils.mobile_nav_config."""

import unittest

from utils.mobile_nav_config import get_mobile_nav_attributes


class TestMobileNavConfig(unittest.TestCase):
    """Unit tests for mobile navigation drawer attributes."""

    def test_open_and_closed_states_set_correct_aria_attributes(self):
        closed = get_mobile_nav_attributes(False)
        self.assertEqual(closed["toggle_aria_expanded"], "false")
        self.assertEqual(closed["drawer_hidden"], "true")

        opened = get_mobile_nav_attributes(True)
        self.assertEqual(opened["toggle_aria_expanded"], "true")
        self.assertEqual(opened["drawer_hidden"], "false")


if __name__ == "__main__":
    unittest.main()
