"""Tests for utils.modal_zoom_layout."""

import unittest

from utils.modal_zoom_layout import MODAL_ZOOM_SAFE_CSS, build_modal_accessibility_config


class TestModalZoomLayout(unittest.TestCase):
    """Unit tests for zoom-safe modal dialog layout and focus trapping."""

    def test_modal_css_constrains_height_and_keeps_footer_controls_reachable(self):
        self.assertIn("max-height: calc(100dvh - 2rem)", MODAL_ZOOM_SAFE_CSS)
        self.assertIn("overflow-y: auto", MODAL_ZOOM_SAFE_CSS)
        self.assertIn("flex-shrink: 0", MODAL_ZOOM_SAFE_CSS)

    def test_modal_accessibility_config_enables_aria_modal_and_focus_trap(self):
        cfg = build_modal_accessibility_config("export-modal", "export-modal-title")
        self.assertEqual(cfg["role"], "dialog")
        self.assertEqual(cfg["aria_modal"], "true")
        self.assertTrue(cfg["trap_focus"])
        self.assertTrue(cfg["restore_focus_on_close"])


if __name__ == "__main__":
    unittest.main()
