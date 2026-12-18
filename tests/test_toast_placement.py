"""Tests for utils.toast_placement."""

import unittest

from utils.toast_placement import ToastDisplayConfig, compute_toast_display_config


class TestToastPlacement(unittest.TestCase):
    """Unit tests for responsive toast placement and accessibility."""

    def test_mobile_viewport_uses_top_center_and_does_not_auto_dismiss_errors(self):
        cfg = compute_toast_display_config(375, severity="error", has_validation_errors=True)
        self.assertIsInstance(cfg, ToastDisplayConfig)
        self.assertEqual(cfg.position, "top-center")
        self.assertEqual(cfg.aria_live, "assertive")
        self.assertEqual(cfg.role, "alert")
        self.assertEqual(cfg.auto_dismiss_ms, 0)
        self.assertTrue(cfg.dismissible)

    def test_desktop_info_toast_uses_bottom_right_and_polite_status(self):
        cfg = compute_toast_display_config(1280, severity="info")
        self.assertEqual(cfg.position, "bottom-right")
        self.assertEqual(cfg.aria_live, "polite")
        self.assertEqual(cfg.role, "status")
        self.assertEqual(cfg.auto_dismiss_ms, 4500)


if __name__ == "__main__":
    unittest.main()
