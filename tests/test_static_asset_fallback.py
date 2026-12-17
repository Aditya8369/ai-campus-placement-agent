"""Tests for utils.static_asset_fallback."""

import unittest

from utils.static_asset_fallback import (
    SYSTEM_FONT_FALLBACK_STACK,
    ControlFallbackSpec,
    audit_controls_for_asset_resilience,
    build_control_fallback,
)


class TestStaticAssetFallback(unittest.TestCase):
    """Unit tests for keeping core controls usable when optional assets fail."""

    def test_icon_only_control_with_aria_label_remains_usable(self):
        spec = build_control_fallback("btn-close", visible_label="", aria_label="Close dialog", icon_only=True)
        self.assertIsInstance(spec, ControlFallbackSpec)
        self.assertTrue(spec.is_usable_without_assets)
        self.assertEqual(spec.aria_label, "Close dialog")

    def test_icon_only_control_without_aria_label_raises_value_error(self):
        with self.assertRaises(ValueError):
            build_control_fallback("btn-mystery", visible_label="", aria_label="", icon_only=True)

    def test_audit_controls_flags_controls_missing_text_and_aria_label(self):
        controls = [
            {"id": "nav-home", "text": "Dashboard", "aria_label": ""},
            {"id": "btn-icon", "text": "", "aria_label": "Download report"},
            {"id": "btn-broken", "text": "", "aria_label": ""},
        ]
        self.assertEqual(audit_controls_for_asset_resilience(controls), ["btn-broken"])
        self.assertIn("sans-serif", SYSTEM_FONT_FALLBACK_STACK)


if __name__ == "__main__":
    unittest.main()
