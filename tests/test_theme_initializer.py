"""Tests for utils.theme_initializer."""

import unittest

from utils.theme_initializer import build_inline_theme_init_script, resolve_initial_theme


class TestThemeInitializer(unittest.TestCase):
    """Unit tests for pre-render theme initialization."""

    def test_saved_theme_overrides_system_preference(self):
        self.assertEqual(resolve_initial_theme("light", system_prefers_dark=True), "light")
        self.assertEqual(resolve_initial_theme("dark", system_prefers_dark=False), "dark")

    def test_missing_or_system_theme_falls_back_to_system_preference(self):
        self.assertEqual(resolve_initial_theme(None, system_prefers_dark=True), "dark")
        self.assertEqual(resolve_initial_theme("system", system_prefers_dark=False), "light")

    def test_inline_script_is_non_blocking_with_try_catch_fallback(self):
        script = build_inline_theme_init_script("my_theme")
        self.assertIn("localStorage.getItem('my_theme')", script)
        self.assertIn("data-theme", script)
        self.assertIn("catch(e)", script)


if __name__ == "__main__":
    unittest.main()
