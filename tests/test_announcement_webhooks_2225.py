"""Tests for Issue #2225: Announcement Slack/Discord Webhooks, Masking, Idempotency & Retries."""

import importlib.util
import sqlite3
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from utils.announcement_webhook_service import (
    WebhookConfigError,
    build_webhook_payload,
    decrypt_webhook_url,
    delete_webhook_channel,
    dispatch_announcement_to_webhooks,
    get_webhook_channel,
    list_webhook_deliveries,
    retry_failed_deliveries,
    save_webhook_channel,
    send_test_webhook_message,
    validate_webhook_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None


def _make_temp_conn_ctx(db_file: Path):
    @contextmanager
    def _temp_conn():
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    return _temp_conn


class TestAnnouncementWebhooks2225(unittest.TestCase):
    def test_url_validation_encryption_and_secret_masking(self):
        slack_url = "https://hooks.slack.com/services/T000AAA/B000BBB/SecretToken99Xy"
        discord_url = "https://discord.com/api/webhooks/123456789/DiscordSecretToken77Zz"

        self.assertEqual(validate_webhook_url(slack_url, "slack")[1], "slack")
        self.assertEqual(validate_webhook_url(discord_url, "discord")[1], "discord")

        for bad_url in (
            "",
            "http://hooks.slack.com/services/T/B/S",
            "https://127.0.0.1/services/T/B/S",
            "https://evil.example.com/webhook",
        ):
            with self.assertRaises(WebhookConfigError):
                validate_webhook_url(bad_url)

        with self.assertRaises(WebhookConfigError):
            validate_webhook_url(slack_url, "discord")

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "wh_mask.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            with patch("utils.announcement_webhook_service.get_db_connection", side_effect=conn_ctx):
                saved = save_webhook_channel(
                    webhook_url=slack_url,
                    channel_type="slack",
                    channel_label="Placements #general",
                    updated_by="admin_1",
                )
                self.assertNotIn("SecretToken99Xy", saved["masked_url"])
                self.assertTrue(saved["masked_url"].endswith("99Xy"))
                self.assertNotIn("webhook_url", saved)
                self.assertNotIn("webhook_url_encrypted", saved)

                fetched = get_webhook_channel()
                self.assertEqual(fetched["masked_url"], saved["masked_url"])

                # Update metadata without re-entering URL preserves encrypted URL cleanly
                updated = save_webhook_channel(channel_label="Placement Alerts", enabled=True)
                self.assertEqual(updated["masked_url"], saved["masked_url"])

                # Confirm raw DB row holds ciphertext rather than plaintext URL
                with conn_ctx() as conn:
                    raw_row = conn.execute(
                        "SELECT webhook_url_encrypted FROM announcement_webhook_channels WHERE id = 'default'"
                    ).fetchone()
                    cipher = raw_row["webhook_url_encrypted"]
                    self.assertTrue(cipher.startswith("enc::wh-v1::"))
                    self.assertNotIn("SecretToken99Xy", cipher)
                    self.assertEqual(decrypt_webhook_url(cipher), slack_url)

                self.assertTrue(delete_webhook_channel())
                self.assertIsNone(get_webhook_channel())

    def test_test_message_and_once_per_announcement_dispatch(self):
        discord_url = "https://discord.com/api/webhooks/987654321/DiscordSecretAbCd"
        sent_calls = []

        def fake_sender(url, payload, timeout):
            sent_calls.append((url, payload))
            return 204, ""

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "wh_once.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            with patch("utils.announcement_webhook_service.get_db_connection", side_effect=conn_ctx):
                save_webhook_channel(webhook_url=discord_url, channel_type="discord")

                # Test message from settings
                test_delivery = send_test_webhook_message(
                    base_url="https://campus.example.edu",
                    http_sender=fake_sender,
                    sleep_fn=lambda _: None,
                )
                self.assertEqual(test_delivery["status"], "delivered")
                self.assertEqual(test_delivery["is_test"], 1)
                self.assertEqual(len(sent_calls), 1)
                self.assertIn("[Test]", sent_calls[0][1]["content"])

                # New active announcement posted once
                ann = {
                    "id": "ann_test_001",
                    "text": "Microsoft off-campus applications close Friday at 6 PM.",
                    "severity": "warning",
                    "link_url": "https://campus.example.edu/announcements",
                    "link_label": "Apply Now",
                    "is_active": True,
                }
                first = dispatch_announcement_to_webhooks(ann, http_sender=fake_sender, sleep_fn=lambda _: None)
                self.assertEqual(len(first), 1)
                self.assertEqual(first[0]["status"], "delivered")
                self.assertEqual(len(sent_calls), 2)
                embed = sent_calls[1][1]["embeds"][0]
                self.assertIn("Urgent", embed["title"])
                self.assertIn("Microsoft off-campus", embed["description"])
                self.assertEqual(embed["url"], "https://campus.example.edu/announcements")

                # Second dispatch for same announcement must NOT repost
                second = dispatch_announcement_to_webhooks(ann, http_sender=fake_sender, sleep_fn=lambda _: None)
                self.assertTrue(second[0]["already_delivered"])
                self.assertEqual(len(sent_calls), 2)

                # Inactive announcement is not dispatched
                inactive = dispatch_announcement_to_webhooks(
                    {"id": "ann_inactive", "text": "Draft", "is_active": False},
                    http_sender=fake_sender,
                )
                self.assertEqual(inactive, [])
                self.assertEqual(len(sent_calls), 2)

    def test_failed_deliveries_are_logged_retried_and_manually_retryable(self):
        slack_url = "https://hooks.slack.com/services/T111/B222/RetrySecretToken"
        attempts = {"count": 0}

        def flaky_then_ok_sender(url, payload, timeout):
            attempts["count"] += 1
            if attempts["count"] < 3:
                return 503, f"Service unavailable reaching {url}"
            return 200, ""

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "wh_retry.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            with patch("utils.announcement_webhook_service.get_db_connection", side_effect=conn_ctx):
                save_webhook_channel(webhook_url=slack_url, channel_type="slack")

                ann = {
                    "id": "ann_flaky_1",
                    "text": "Infosys pre-placement talk starts at 3 PM.",
                    "severity": "info",
                    "link_url": "https://campus.example.edu/drive",
                    "link_label": "Join Talk",
                    "is_active": True,
                }
                # 3 automatic attempts -> fails twice then succeeds on 3rd attempt
                res = dispatch_announcement_to_webhooks(
                    ann,
                    max_attempts=3,
                    retry_delays=(0.0, 0.0),
                    http_sender=flaky_then_ok_sender,
                    sleep_fn=lambda _: None,
                )
                self.assertEqual(res[0]["status"], "delivered")
                self.assertEqual(res[0]["attempt_count"], 3)

                # Persistent failure logs failed status & sanitized error (no URL leaked), then manual retry succeeds
                with conn_ctx() as conn:
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS announcements (
                            id TEXT PRIMARY KEY,
                            text TEXT NOT NULL,
                            severity TEXT NOT NULL DEFAULT 'info',
                            start_time TEXT NOT NULL,
                            end_time TEXT NOT NULL,
                            link_url TEXT,
                            link_label TEXT,
                            is_active INTEGER NOT NULL DEFAULT 1,
                            created_by TEXT NOT NULL
                        )
                        """
                    )
                    conn.execute(
                        "INSERT INTO announcements (id, text, severity, start_time, end_time, link_url, link_label, is_active, created_by) "
                        "VALUES ('ann_fail_2', 'TCS slot updated', 'info', '2026-12-19T10:00', '2026-12-20T10:00', 'https://campus.example.edu/tcs', 'Details', 1, 'admin')"
                    )
                    conn.commit()

                failed_res = dispatch_announcement_to_webhooks(
                    {"id": "ann_fail_2", "text": "TCS slot updated", "severity": "info", "is_active": True},
                    max_attempts=2,
                    retry_delays=(0.0,),
                    http_sender=lambda u, p, t: (500, f"Upstream failed on {u}"),
                    sleep_fn=lambda _: None,
                )
                self.assertEqual(failed_res[0]["status"], "failed")
                self.assertEqual(failed_res[0]["attempt_count"], 2)
                self.assertNotIn("RetrySecretToken", failed_res[0]["error_message"])
                self.assertIn("[REDACTED_WEBHOOK_URL]", failed_res[0]["error_message"])

                deliveries = list_webhook_deliveries(limit=10)
                self.assertEqual(len(deliveries), 2)

                retried = retry_failed_deliveries(
                    delivery_id=failed_res[0]["id"],
                    http_sender=lambda u, p, t: (200, ""),
                    sleep_fn=lambda _: None,
                )
                self.assertEqual(len(retried), 1)
                self.assertEqual(retried[0]["status"], "delivered")
                self.assertEqual(retried[0]["attempt_count"], 3)

    def test_slack_and_discord_payloads_include_title_summary_and_link(self):
        slack_p = build_webhook_payload(
            "slack",
            title="[Urgent] Placement Update",
            summary="Interview schedule published.",
            link_url="https://campus.example.edu/schedule",
            link_label="Open Schedule",
        )
        self.assertIn("Placement Update", slack_p["text"])
        self.assertIn("Interview schedule published.", slack_p["text"])
        self.assertIn("https://campus.example.edu/schedule", slack_p["text"])

        discord_p = build_webhook_payload(
            "discord",
            title="[Notice] Workshop",
            summary="Resume clinic tomorrow.",
            link_url="https://campus.example.edu/workshop",
        )
        self.assertEqual(discord_p["embeds"][0]["title"], "[Notice] Workshop")
        self.assertEqual(discord_p["embeds"][0]["description"], "Resume clinic tomorrow.")
        self.assertEqual(discord_p["embeds"][0]["url"], "https://campus.example.edu/workshop")

    def test_admin_template_and_routes_wire_webhook_settings(self):
        html = (REPO_ROOT / "templates" / "admin_announcements.html").read_text(encoding="utf-8")
        self.assertIn('id="webhookSettingsForm"', html)
        self.assertIn('id="btnSendTestWebhook"', html)
        self.assertIn('id="webhookUrlInput"', html)
        self.assertIn('type="password"', html)
        self.assertIn('id="webhookDeliveriesTable"', html)
        self.assertIn("btn-retry-webhook", html)

        admin_py = (REPO_ROOT / "routes" / "admin.py").read_text(encoding="utf-8")
        self.assertIn("/api/admin/announcements/webhooks", admin_py)
        self.assertIn("/api/admin/announcements/webhooks/test", admin_py)
        self.assertIn("/api/admin/announcements/webhooks/retry/<delivery_id>", admin_py)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP admin endpoint tests")
    def test_admin_webhook_endpoints_enforce_admin_auth_and_masking(self):
        from app import create_app

        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "flask_wh.db"
            conn_ctx = _make_temp_conn_ctx(db_file)
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            client = app.test_client()

            with patch("utils.announcement_webhook_service.get_db_connection", side_effect=conn_ctx):
                self.assertEqual(client.get("/api/admin/announcements/webhooks").status_code, 403)
                with client.session_transaction() as sess:
                    sess["role"] = "admin"
                    sess["user_id"] = "admin_2225"

                save_res = client.post(
                    "/api/admin/announcements/webhooks",
                    json={
                        "channel_type": "slack",
                        "webhook_url": "https://hooks.slack.com/services/T1/B2/FlaskSecret88",
                    },
                )
                self.assertEqual(save_res.status_code, 200)
                body = save_res.get_json()
                self.assertNotIn("FlaskSecret88", body["channel"]["masked_url"])


if __name__ == "__main__":
    unittest.main()
