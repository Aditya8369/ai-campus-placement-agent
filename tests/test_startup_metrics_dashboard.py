"""Tests for utils.startup_metrics_dashboard."""

import unittest

from utils.startup_metrics_dashboard import build_startup_metrics_summary


class TestStartupMetricsDashboard(unittest.TestCase):
    """Unit tests for privacy-safe startup metrics dashboard."""

    def test_aggregates_cold_starts_and_error_rate_without_pii(self):
        summary = build_startup_metrics_summary([120.0, 240.0, 180.0], total_requests=200, error_count=2)
        self.assertEqual(summary["sample_count"], 3)
        self.assertEqual(summary["avg_cold_start_ms"], 180.0)
        self.assertEqual(summary["max_cold_start_ms"], 240.0)
        self.assertEqual(summary["error_rate_percent"], 1.0)
        self.assertFalse(summary["contains_pii"])


if __name__ == "__main__":
    unittest.main()
