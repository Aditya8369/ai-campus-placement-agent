"""Tests for opt-in web push notifications, quiet hours, cleanup, and unsubscribe (#1135)."""

import importlib.util
import json
import os
import sqlite3
import sys
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Lightweight fallback stubs when running core tests without optional runtime deps installed.
if "dotenv" not in sys.modules and importlib.util.find_spec("dotenv") is None:
    dotenv_stub = types.ModuleType("dotenv")
    dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = dotenv_stub

HAS_FLASK = importlib.util.find_spec("flask") is not None

if not HAS_FLASK and "utils.database" not in sys.modules:
    db_stub = types.ModuleType("utils.database")
    db_stub.get_db_connection = lambda: sqlite3.connect(":memory:")
    sys.modules["utils.database"] = db_stub

from db.migrations import _migration_022_web_push_notifications  # noqa: E402
from utils.web_push_service import (  # noqa: E402
    PushDeliveryError,
    build_safe_push_payload,
    dispatch_due_deadline_push_notifications,
    ensure_web_push_tables,
    get_push_preferences,
    get_vapid_config,
    is_within_quiet_hours,
    list_user_push_subscriptions,
    register_push_subscription,
    send_push_to_user,
    unsubscribe_push_device,
    update_push_preferences,
)


def _create_isolated_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    ensure_web_push_tables(conn)
    conn.execute(
        """
        CREATE TABLE student_notification_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            category TEXT NOT NULL,
            enabled BOOLEAN NOT NULL DEFAULT 1,
            email_enabled BOOLEAN NOT NULL DEFAULT 1,
            in_app_enabled BOOLEAN NOT NULL DEFAULT 1,
            frequency TEXT NOT NULL DEFAULT 'realtime',
            UNIQUE(user_id, category)
        )
        """
    )
    conn.commit()
    return conn


class TestWebPushSubscriptionsAndDispatch(unittest.TestCase):
    """Covers VAPID config, opt-in dispatch, quiet hours, cleanup on 410/404, and unsubscribe."""

    def setUp(self):
        self.conn = _create_isolated_db()
        self.env_patcher = patch.dict(
            os.environ,
            {
                "VAPID_PUBLIC_KEY": "BTestPublicKey123",
                "VAPID_PRIVATE_KEY": "TestPrivateKey456",
                "VAPID_CLAIMS_SUB": "mailto:test@campus.edu",
            },
        )
        self.env_patcher.start()

    def tearDown(self):
        self.env_patcher.stop()
        self.conn.close()

    def test_vapid_env_and_minimal_endpoint_storage(self):
        cfg = get_vapid_config()
        self.assertTrue(cfg["configured"])
        self.assertEqual(cfg["public_key"], "BTestPublicKey123")
        self.assertEqual(cfg["subject"], "mailto:test@campus.edu")

        # Stores endpoint-only or standard subscription without PII columns
        register_push_subscription(
            "stu_push_1",
            {"endpoint": "https://fcm.googleapis.com/fcm/send/device-abc"},
            conn=self.conn,
        )
        subs = list_user_push_subscriptions("stu_push_1", conn=self.conn)
        self.assertEqual(len(subs), 1)
        self.assertEqual(subs[0]["endpoint"], "https://fcm.googleapis.com/fcm/send/device-abc")

        cols = {
            r[1]
            for r in self.conn.execute("PRAGMA table_info(web_push_subscriptions)").fetchall()
        }
        self.assertEqual(cols, {"id", "user_id", "endpoint", "p256dh", "auth", "created_at", "updated_at"})

        # Reject invalid/non-https endpoints
        with self.assertRaises(ValueError):
            register_push_subscription("stu_push_1", {"endpoint": "javascript:alert(1)"}, conn=self.conn)
        with self.assertRaises(ValueError):
            register_push_subscription("stu_push_1", {"endpoint": "http://insecure.example.com/push"}, conn=self.conn)

    def test_opted_in_user_receives_due_reminder_push_without_personal_details(self):
        register_push_subscription(
            "stu_opt_in",
            {"endpoint": "https://push.example.com/sub/opt-in", "keys": {"p256dh": "k1", "auth": "a1"}},
            conn=self.conn,
        )
        # Non-opted user has no push enabled
        register_push_subscription(
            "stu_opt_out",
            {"endpoint": "https://push.example.com/sub/opt-out"},
            conn=self.conn,
        )
        update_push_preferences("stu_opt_out", push_enabled=False, conn=self.conn)

        mock_sender = MagicMock()
        reminders = [
            {
                "id": "rem_1",
                "student_id": "stu_opt_in",
                "company_name": "Acme Corp",
                "title": "Alice Private Resume Note",
                "urgency_level": "urgent",
                "days_remaining": 0,
            },
            {
                "id": "rem_2",
                "student_id": "stu_opt_out",
                "company_name": "Beta Corp",
                "title": "Bob Deadline",
                "urgency_level": "upcoming",
                "days_remaining": 1,
            },
        ]

        summary = dispatch_due_deadline_push_notifications(
            reminders,
            now_dt=datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc),
            push_sender=mock_sender,
            conn=self.conn,
        )
        self.assertEqual(summary["sent_count"], 1)
        self.assertEqual(summary["skipped_count"], 1)
        self.assertEqual(mock_sender.call_count, 1)

        sent_payload = json.loads(mock_sender.call_args.kwargs["data"])
        body_and_title = f"{sent_payload['title']} {sent_payload['body']}"
        self.assertNotIn("stu_opt_in", body_and_title)
        self.assertNotIn("Alice", body_and_title)
        self.assertNotIn("Acme", body_and_title)

        # Second run does not double-send the already dispatched reminder
        second = dispatch_due_deadline_push_notifications(
            reminders,
            now_dt=datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc),
            push_sender=mock_sender,
            conn=self.conn,
        )
        self.assertEqual(second["sent_count"], 0)
        self.assertEqual(mock_sender.call_count, 1)

    def test_quiet_hours_and_category_preferences_respected(self):
        register_push_subscription(
            "stu_quiet",
            {"endpoint": "https://push.example.com/sub/quiet"},
            conn=self.conn,
        )
        update_push_preferences(
            "stu_quiet",
            push_enabled=True,
            quiet_hours_enabled=True,
            quiet_start="22:00",
            quiet_end="07:00",
            timezone_offset_minutes=0,
            conn=self.conn,
        )

        # Overnight wrap: 23:30 UTC falls in quiet hours
        quiet_prefs = get_push_preferences("stu_quiet", conn=self.conn)
        self.assertTrue(is_within_quiet_hours(quiet_prefs, datetime(2026, 12, 3, 23, 30, tzinfo=timezone.utc)))
        self.assertFalse(is_within_quiet_hours(quiet_prefs, datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)))

        mock_sender = MagicMock()
        payload = build_safe_push_payload(days_remaining=1)

        quiet_res = send_push_to_user(
            "stu_quiet",
            payload,
            now_dt=datetime(2026, 12, 3, 23, 30, tzinfo=timezone.utc),
            push_sender=mock_sender,
            conn=self.conn,
        )
        self.assertEqual(quiet_res["sent_count"], 0)
        self.assertEqual(quiet_res["skipped_reason"], "quiet_hours")
        mock_sender.assert_not_called()

        # Disabled category in student_notification_preferences blocks push too
        self.conn.execute(
            "INSERT INTO student_notification_preferences (user_id, category, enabled) VALUES (?, 'interview_reminders', 0)",
            ("stu_quiet",),
        )
        self.conn.commit()
        cat_blocked = send_push_to_user(
            "stu_quiet",
            payload,
            now_dt=datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc),
            push_sender=mock_sender,
            conn=self.conn,
        )
        self.assertEqual(cat_blocked["sent_count"], 0)
        self.assertEqual(cat_blocked["skipped_reason"], "category_disabled")

    def test_invalid_subscriptions_removed_automatically_on_410_or_404(self):
        register_push_subscription(
            "stu_cleanup",
            {"endpoint": "https://push.example.com/sub/valid-device"},
            conn=self.conn,
        )
        register_push_subscription(
            "stu_cleanup",
            {"endpoint": "https://push.example.com/sub/expired-410"},
            conn=self.conn,
        )
        register_push_subscription(
            "stu_cleanup",
            {"endpoint": "https://push.example.com/sub/transient-503"},
            conn=self.conn,
        )

        def flaky_sender(subscription_info, data, vapid_private_key, vapid_claims):
            ep = subscription_info["endpoint"]
            if "expired-410" in ep:
                raise PushDeliveryError("Subscription expired", status_code=410)
            if "transient-503" in ep:
                raise PushDeliveryError("Gateway timeout", status_code=503)

        res = send_push_to_user(
            "stu_cleanup",
            build_safe_push_payload(days_remaining=2),
            push_sender=flaky_sender,
            conn=self.conn,
        )
        self.assertEqual(res["sent_count"], 1)
        self.assertEqual(res["removed_count"], 1)
        self.assertEqual(res["failed_count"], 1)

        remaining_endpoints = {
            s["endpoint"] for s in list_user_push_subscriptions("stu_cleanup", conn=self.conn)
        }
        self.assertEqual(
            remaining_endpoints,
            {
                "https://push.example.com/sub/valid-device",
                "https://push.example.com/sub/transient-503",
            },
        )

    def test_unsubscribe_stops_further_messages(self):
        register_push_subscription(
            "stu_unsub",
            {"endpoint": "https://push.example.com/sub/device-1"},
            conn=self.conn,
        )
        mock_sender = MagicMock()
        res_before = send_push_to_user("stu_unsub", build_safe_push_payload(), push_sender=mock_sender, conn=self.conn)
        self.assertEqual(res_before["sent_count"], 1)

        unsub = unsubscribe_push_device(
            "stu_unsub",
            endpoint="https://push.example.com/sub/device-1",
            conn=self.conn,
        )
        self.assertEqual(unsub["removed_count"], 1)
        self.assertFalse(unsub["preferences"]["push_enabled"])
        self.assertEqual(list_user_push_subscriptions("stu_unsub", conn=self.conn), [])

        res_after = send_push_to_user("stu_unsub", build_safe_push_payload(), push_sender=mock_sender, conn=self.conn)
        self.assertEqual(res_after["sent_count"], 0)
        self.assertEqual(mock_sender.call_count, 1)

    def test_service_worker_and_migration_022(self):
        sw_text = (REPO_ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("addEventListener('push'", sw_text)
        self.assertIn("showNotification", sw_text)
        self.assertIn("addEventListener('notificationclick'", sw_text)

        legacy = sqlite3.connect(":memory:")
        try:
            cur = legacy.cursor()
            _migration_022_web_push_notifications(cur)
            _migration_022_web_push_notifications(cur)
            legacy.commit()
            tables = {
                r[0]
                for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            self.assertTrue({"web_push_subscriptions", "user_push_preferences", "web_push_dispatch_log"} <= tables)
        finally:
            legacy.close()


@unittest.skipUnless(HAS_FLASK, "Flask not installed in current Python environment")
class TestWebPushRoutes(unittest.TestCase):
    """End-to-end Flask tests for push VAPID key, subscribe, quiet hours, and unsubscribe endpoints."""

    def test_push_routes_auth_subscribe_prefs_and_unsubscribe(self):
        from app import app
        from utils.database import get_db_connection

        app.config["TESTING"] = True
        uid = "push_route_student"
        with get_db_connection() as conn:
            ensure_web_push_tables(conn)
            conn.execute("DELETE FROM web_push_subscriptions WHERE user_id = ?", (uid,))
            conn.execute("DELETE FROM user_push_preferences WHERE user_id = ?", (uid,))
            conn.commit()

        with patch.dict(
            os.environ,
            {
                "VAPID_PUBLIC_KEY": "BFakeRoutePublicKey",
                "VAPID_PRIVATE_KEY": "FakeRoutePrivateKey",
            },
        ):
            with app.test_client() as anon:
                self.assertEqual(anon.get("/api/push/vapid-public-key").status_code, 401)
                self.assertEqual(anon.post("/api/push/subscribe", json={"endpoint": "https://push.example.com/1"}).status_code, 401)

            with app.test_client() as client:
                with client.session_transaction() as sess:
                    sess["user_id"] = uid

                vapid_res = client.get("/api/push/vapid-public-key")
                self.assertEqual(vapid_res.status_code, 200)
                self.assertEqual(vapid_res.get_json()["public_key"], "BFakeRoutePublicKey")

                sub_res = client.post(
                    "/api/push/subscribe",
                    json={"subscription": {"endpoint": "https://push.example.com/device-r1"}},
                )
                self.assertEqual(sub_res.status_code, 200)
                self.assertTrue(sub_res.get_json()["preferences"]["push_enabled"])

                pref_res = client.post(
                    "/api/push/preferences",
                    json={"quiet_hours_enabled": True, "quiet_start": "22:30", "quiet_end": "06:30"},
                )
                self.assertEqual(pref_res.status_code, 200)
                self.assertTrue(pref_res.get_json()["preferences"]["quiet_hours_enabled"])

                unsub_res = client.post("/api/push/unsubscribe", json={"disable_all": True})
                self.assertEqual(unsub_res.status_code, 200)
                self.assertFalse(unsub_res.get_json()["preferences"]["push_enabled"])
                self.assertEqual(unsub_res.get_json()["remaining_devices"], 0)


if __name__ == "__main__":
    unittest.main()
