import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.ai_quota_service import AIQuotaManager
from utils.pii_redactor import redact_pii


class TestAIQuotaService(unittest.TestCase):
    def setUp(self):
        self.manager = AIQuotaManager()

    def test_limits_are_configurable_via_env_vars(self):
        with patch.dict(
            os.environ,
            {
                "AI_QUOTA_ENABLED": "true",
                "AI_SESSION_QUOTA_LIMIT": "7",
                "AI_SESSION_QUOTA_WINDOW_SECONDS": "1200",
                "AI_GLOBAL_DAILY_CAP": "99",
            },
            clear=False,
        ):
            limits = self.manager.get_limits()
            self.assertTrue(limits["enabled"])
            self.assertEqual(limits["session_limit"], 7)
            self.assertEqual(limits["session_window_seconds"], 1200)
            self.assertEqual(limits["global_daily_cap"], 99)

    def test_session_limit_tracks_remaining_blocks_and_resets_after_window(self):
        env = {
            "AI_QUOTA_ENABLED": "true",
            "AI_SESSION_QUOTA_LIMIT": "2",
            "AI_SESSION_QUOTA_WINDOW_SECONDS": "600",
            "AI_GLOBAL_DAILY_CAP": "100",
        }
        with patch.dict(os.environ, env, clear=False):
            t0 = 1_700_000_000.0

            ok1, s1 = self.manager.check_and_consume("sess-a", is_ai_call=True, now_ts=t0)
            self.assertTrue(ok1)
            self.assertEqual(s1["session_remaining"], 1)

            ok2, s2 = self.manager.check_and_consume("sess-a", is_ai_call=True, now_ts=t0 + 10)
            self.assertTrue(ok2)
            self.assertEqual(s2["session_remaining"], 0)

            # Third call in same window is blocked with reset time
            ok3, s3 = self.manager.check_and_consume("sess-a", is_ai_call=True, now_ts=t0 + 20)
            self.assertFalse(ok3)
            self.assertEqual(s3["reason"], "session_quota_exceeded")
            self.assertEqual(s3["http_status"], 429)
            self.assertEqual(s3["session_remaining"], 0)
            self.assertIsNotNone(s3["session_reset_at"])
            self.assertGreater(s3["session_reset_seconds"], 0)
            self.assertIn("0 remaining", s3["message"])

            # Different session is unaffected
            ok_other, _ = self.manager.check_and_consume("sess-b", is_ai_call=True, now_ts=t0 + 20)
            self.assertTrue(ok_other)

            # After window expires for both earlier calls, sess-a can run again with 1 remaining
            ok_after, s_after = self.manager.check_and_consume("sess-a", is_ai_call=True, now_ts=t0 + 615)
            self.assertTrue(ok_after)
            self.assertEqual(s_after["session_remaining"], 1)

    def test_global_daily_cap_pauses_ai_calls_with_maintenance_message(self):
        env = {
            "AI_QUOTA_ENABLED": "true",
            "AI_SESSION_QUOTA_LIMIT": "10",
            "AI_SESSION_QUOTA_WINDOW_SECONDS": "3600",
            "AI_GLOBAL_DAILY_CAP": "3",
        }
        with patch.dict(os.environ, env, clear=False):
            t0 = 1_700_000_000.0
            self.assertTrue(self.manager.check_and_consume("sess-1", is_ai_call=True, now_ts=t0)[0])
            self.assertTrue(self.manager.check_and_consume("sess-2", is_ai_call=True, now_ts=t0 + 1)[0])
            self.assertTrue(self.manager.check_and_consume("sess-3", is_ai_call=True, now_ts=t0 + 2)[0])

            # 4th call across a fresh session hits global daily cap
            ok4, s4 = self.manager.check_and_consume("sess-4", is_ai_call=True, now_ts=t0 + 3)
            self.assertFalse(ok4)
            self.assertEqual(s4["reason"], "global_daily_cap")
            self.assertEqual(s4["http_status"], 503)
            self.assertTrue(s4["global_cap_reached"])
            self.assertIn("maintenance", s4["maintenance_message"].lower())
            self.assertIsNotNone(s4["global_reset_at"])

            # Next UTC day resets global daily cap
            next_day = t0 + 86400
            ok_next, _ = self.manager.check_and_consume("sess-4", is_ai_call=True, now_ts=next_day)
            self.assertTrue(ok_next)

    def test_rule_based_features_never_blocked_when_limits_reached(self):
        env = {
            "AI_QUOTA_ENABLED": "true",
            "AI_SESSION_QUOTA_LIMIT": "1",
            "AI_SESSION_QUOTA_WINDOW_SECONDS": "3600",
            "AI_GLOBAL_DAILY_CAP": "1",
        }
        with patch.dict(os.environ, env, clear=False):
            t0 = 1_700_000_000.0
            # Exhaust both session and global daily cap
            self.assertTrue(self.manager.check_and_consume("sess-x", is_ai_call=True, now_ts=t0)[0])
            self.assertFalse(self.manager.check_and_consume("sess-x", is_ai_call=True, now_ts=t0 + 1)[0])

            # Rule-based quota check (is_ai_call=False) is never blocked
            ok_rule, status_rule = self.manager.check_and_consume("sess-x", is_ai_call=False, now_ts=t0 + 2)
            self.assertTrue(ok_rule)
            self.assertEqual(status_rule["reason"], "rule_based_exempt")

            # Rule-based services continue working normally
            redacted = redact_pii("Email: test@example.invalid", enabled=True)
            self.assertIn("[EMAIL]", redacted)


if __name__ == "__main__":
    unittest.main()
