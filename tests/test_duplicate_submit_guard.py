"""Tests for utils.duplicate_submit_guard."""

import time
import unittest

from utils.duplicate_submit_guard import DuplicateSubmitGuard, InFlightSubmission


class TestDuplicateSubmitGuard(unittest.TestCase):
    """Unit tests for preventing duplicate resume submissions on double-click."""

    def test_second_acquire_while_in_flight_returns_existing_request(self):
        guard = DuplicateSubmitGuard()
        key = guard.build_submission_key("Python developer", "Backend", "Acme")

        acquired1, sub1 = guard.acquire("u1", key, "req-1")
        acquired2, sub2 = guard.acquire("u1", key, "req-2")

        self.assertTrue(acquired1)
        self.assertFalse(acquired2)
        self.assertIsInstance(sub1, InFlightSubmission)
        self.assertEqual(sub2.request_id, "req-1")
        self.assertTrue(guard.is_in_flight("u1", key))

    def test_release_allows_new_submission(self):
        guard = DuplicateSubmitGuard()
        key = guard.build_submission_key("Resume")
        guard.acquire("u1", key, "req-1")
        self.assertTrue(guard.release("u1", key, request_id="req-1"))
        self.assertFalse(guard.is_in_flight("u1", key))

        acquired_again, sub_again = guard.acquire("u1", key, "req-2")
        self.assertTrue(acquired_again)
        self.assertEqual(sub_again.request_id, "req-2")

    def test_release_with_mismatched_request_id_does_not_clear_slot(self):
        guard = DuplicateSubmitGuard()
        key = guard.build_submission_key("Resume")
        guard.acquire("u1", key, "req-1")
        self.assertFalse(guard.release("u1", key, request_id="req-other"))
        self.assertTrue(guard.is_in_flight("u1", key))

    def test_stale_submission_is_evicted_after_timeout(self):
        guard = DuplicateSubmitGuard(stale_timeout_seconds=1)
        key = guard.build_submission_key("Resume")
        guard.acquire("u1", key, "req-1")
        time.sleep(1.15)
        self.assertFalse(guard.is_in_flight("u1", key))


if __name__ == "__main__":
    unittest.main()
