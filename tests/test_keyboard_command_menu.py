"""Tests for utils.keyboard_command_menu."""

import unittest

from utils.keyboard_command_menu import filter_command_menu


class TestKeyboardCommandMenu(unittest.TestCase):
    """Unit tests for keyboard command menu."""

    def test_empty_query_returns_all_actions_and_filter_narrows_results(self):
        all_cmds = filter_command_menu("")
        self.assertGreaterEqual(len(all_cmds), 5)
        filtered = filter_command_menu("coding")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["url"], "/coding-practice")


if __name__ == "__main__":
    unittest.main()
