"""Tests for utils.idempotent_analysis_store."""

import time
import unittest

from utils.idempotent_analysis_store import (
    IdempotencyConflictError,
    IdempotentAnalysisRecord,
    IdempotentAnalysisStore,
)


class TestIdempotentAnalysisStore(unittest.TestCase):
    """Unit tests for idempotent analysis retry handling."""

    def test_execute_idempotent_runs_once_and_replays_cached_result(self):
        store = IdempotentAnalysisStore()
        calls = {"count": 0}

        def run_analysis():
            calls["count"] += 1
            return {"ats_score": 84, "summary": "Strong backend fit"}

        payload = {"resume_id": "r1", "role": "Backend Engineer"}
        first_result, first_replayed = store.execute_idempotent("u1", "req-100", payload, run_analysis)
        second_result, second_replayed = store.execute_idempotent("u1", "req-100", payload, run_analysis)

        self.assertFalse(first_replayed)
        self.assertTrue(second_replayed)
        self.assertEqual(calls["count"], 1)
        self.assertEqual(first_result, second_result)

    def test_different_users_with_same_request_id_are_isolated(self):
        store = IdempotentAnalysisStore()
        payload = {"resume_id": "r1"}

        res_u1, rep_u1 = store.execute_idempotent("u1", "req-1", payload, lambda: {"user": "u1"})
        res_u2, rep_u2 = store.execute_idempotent("u2", "req-1", payload, lambda: {"user": "u2"})

        self.assertFalse(rep_u1)
        self.assertFalse(rep_u2)
        self.assertEqual(res_u1["user"], "u1")
        self.assertEqual(res_u2["user"], "u2")

    def test_reusing_request_id_with_different_payload_raises_conflict(self):
        store = IdempotentAnalysisStore()
        store.begin_or_replay("u1", "req-2", {"role": "Backend"})

        with self.assertRaises(IdempotencyConflictError):
            store.begin_or_replay("u1", "req-2", {"role": "Frontend"})

    def test_in_progress_request_returns_in_progress_status_on_retry(self):
        store = IdempotentAnalysisStore()
        payload = {"resume_id": "r2"}
        is_new, rec = store.begin_or_replay("u1", "req-3", payload)
        self.assertTrue(is_new)
        self.assertEqual(rec.status, "in_progress")

        result, replayed = store.execute_idempotent("u1", "req-3", payload, lambda: {"ats_score": 90})
        self.assertTrue(replayed)
        self.assertEqual(result["status"], "in_progress")

    def test_failed_runner_marks_record_failed_and_propagates_exception(self):
        store = IdempotentAnalysisStore()
        payload = {"resume_id": "r3"}

        def failing_runner():
            raise RuntimeError("Provider timeout")

        with self.assertRaises(RuntimeError):
            store.execute_idempotent("u1", "req-4", payload, failing_runner)

        rec = store.get_record("u1", "req-4")
        self.assertIsInstance(rec, IdempotentAnalysisRecord)
        self.assertEqual(rec.status, "failed")
        self.assertIn("Provider timeout", rec.error)

    def test_clear_record_allows_fresh_execution(self):
        store = IdempotentAnalysisStore()
        payload = {"resume_id": "r4"}
        store.execute_idempotent("u1", "req-5", payload, lambda: {"attempt": 1})
        self.assertTrue(store.clear_record("u1", "req-5"))
        self.assertFalse(store.clear_record("u1", "req-5"))

        result, replayed = store.execute_idempotent("u1", "req-5", payload, lambda: {"attempt": 2})
        self.assertFalse(replayed)
        self.assertEqual(result["attempt"], 2)

    def test_ttl_expiration_purges_old_records(self):
        store = IdempotentAnalysisStore(ttl_seconds=1)
        payload = {"resume_id": "r5"}
        store.execute_idempotent("u1", "req-6", payload, lambda: {"v": 1})
        time.sleep(1.15)
        self.assertIsNone(store.get_record("u1", "req-6"))

    def test_empty_request_id_raises_value_error(self):
        store = IdempotentAnalysisStore()
        with self.assertRaises(ValueError):
            store.begin_or_replay("u1", "   ", {"a": 1})

    def test_record_to_dict_tracks_hit_count(self):
        store = IdempotentAnalysisStore()
        payload = {"resume_id": "r6"}
        store.execute_idempotent("u1", "req-7", payload, lambda: {"ok": True})
        store.execute_idempotent("u1", "req-7", payload, lambda: {"ok": True})
        rec = store.get_record("u1", "req-7")
        data = rec.to_dict()
        self.assertEqual(data["hit_count"], 1)
        self.assertEqual(data["status"], "completed")

    def test_get_stats_and_purge_user_records(self):
        store = IdempotentAnalysisStore()
        store.execute_idempotent("u1", "r1", {"a": 1}, lambda: {"ok": True})
        store.begin_or_replay("u2", "r2", {"a": 2})

        stats = store.get_stats()
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(stats["in_progress"], 1)

        removed = store.purge_user_records("u1")
        self.assertEqual(removed, 1)
        self.assertIsNone(store.get_record("u1", "r1"))
        self.assertIsNotNone(store.get_record("u2", "r2"))


if __name__ == "__main__":
    unittest.main()
