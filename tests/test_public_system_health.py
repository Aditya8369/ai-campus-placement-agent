"""Tests for utils.public_system_health."""

import unittest

from utils.public_system_health import build_public_system_health_page


class TestPublicSystemHealth(unittest.TestCase):
    """Unit tests for public system health page."""

    def test_overall_operational_and_degraded_states(self):
        ok_page = build_public_system_health_page(True, True, True)
        self.assertEqual(ok_page["overall_status"], "operational")
        self.assertEqual(len(ok_page["components"]), 3)

        deg_page = build_public_system_health_page(True, False, True)
        self.assertEqual(deg_page["overall_status"], "degraded")


if __name__ == "__main__":
    unittest.main()
