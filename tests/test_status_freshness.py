"""Tests for utils.status_freshness."""

import unittest

from utils.status_freshness import HealthFreshnessResult, evaluate_health_freshness


class TestStatusFreshness(unittest.TestCase):
    """Unit tests for identifying stale status-page health results."""

    def test_recent_successful_check_is_current(self):
        res = evaluate_health_freshness(last_checked_at=1000.0, last_healthy=True, now=1030.0)
        self.assertIsInstance(res, HealthFreshnessResult)
        self.assertEqual(res.freshness, "current")
        self.assertTrue(res.is_healthy)
        self.assertEqual(res.age_seconds, 30)

    def test_old_or_failed_refresh_is_marked_stale(self):
        res_old = evaluate_health_freshness(last_checked_at=1000.0, last_healthy=True, now=1300.0)
        self.assertEqual(res_old.freshness, "stale")
        self.assertIn("Stale", res_old.status_label)

        res_failed = evaluate_health_freshness(
            last_checked_at=1000.0, last_healthy=True, refresh_failed=True, now=1005.0
        )
        self.assertEqual(res_failed.freshness, "stale")
        self.assertTrue(res_failed.refresh_failed)

    def test_missing_check_is_unavailable(self):
        res = evaluate_health_freshness(last_checked_at=None, last_healthy=None)
        self.assertEqual(res.freshness, "unavailable")
        self.assertFalse(res.is_healthy)


if __name__ == "__main__":
    unittest.main()
