"""
Announcement Webhook Delivery Service (#2225)
=============================================
Encrypts and stores Slack/Discord webhook URLs for urgent announcements, masks
saved URLs from display/responses, dispatches each new active announcement once
per configured channel with title/summary/link, logs failures cleanly, retries
failed deliveries, and supports admin test messages.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from db.connection import get_connection as get_db_connection

logger = logging.getLogger(__name__)

VALID_CHANNEL_TYPES = ("slack", "discord")
DEFAULT_CHANNEL_ID = "default"
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_RETRY_DELAYS = (0.25, 0.75)
DEFAULT_TIMEOUT_SECONDS = 5.0
_CIPHER_PREFIX = "enc::wh-v1::"

_SLACK_HOSTS = frozenset({"hooks.slack.com", "hooks.slack-gov.com"})
_DISCORD_HOSTS = frozenset({"discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com"})


class WebhookConfigError(ValueError):
    """Raised when webhook channel settings or URLs fail validation."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_webhook_tables(cursor: sqlite3.Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS announcement_webhook_channels (
            id TEXT PRIMARY KEY,
            channel_type TEXT NOT NULL,
            channel_label TEXT NOT NULL DEFAULT 'Announcements',
            webhook_url_encrypted TEXT NOT NULL,
            masked_url TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            updated_by TEXT NOT NULL DEFAULT 'admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS announcement_webhook_deliveries (
            id TEXT PRIMARY KEY,
            announcement_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            channel_type TEXT NOT NULL,
            is_test INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            attempt_count INTEGER NOT NULL DEFAULT 0,
            http_status INTEGER,
            error_message TEXT NOT NULL DEFAULT '',
            last_attempt_at TIMESTAMP,
            delivered_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(channel_id, announcement_id)
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_wh_deliveries_created "
        "ON announcement_webhook_deliveries(created_at DESC)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_wh_deliveries_status "
        "ON announcement_webhook_deliveries(status, last_attempt_at DESC)"
    )


def _derive_master_key() -> bytes:
    secret = (
        os.getenv("WEBHOOK_ENCRYPTION_KEY")
        or os.getenv("RESUME_TEXT_ENCRYPTION_KEY")
        or os.getenv("FLASK_SECRET_KEY")
        or os.getenv("SECRET_KEY")
        or "ai-campus-webhook-local-dev-key"
    )
    return hashlib.sha256(secret.encode("utf-8")).digest()


def _keystream(master_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(
            master_key,
            nonce + counter.to_bytes(4, "big"),
            hashlib.sha256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_webhook_url(plaintext_url: str) -> str:
    """Encrypt a webhook URL at rest using authenticated HMAC-SHA256 stream encryption."""
    raw = plaintext_url.encode("utf-8")
    nonce = secrets.token_bytes(16)
    master = _derive_master_key()
    stream = _keystream(master, nonce, len(raw))
    cipher = bytes(a ^ b for a, b in zip(raw, stream))
    mac = hmac.new(master, b"wh-auth::" + nonce + cipher, hashlib.sha256).digest()
    return (
        _CIPHER_PREFIX
        + base64.urlsafe_b64encode(nonce).decode("ascii")
        + "::"
        + base64.urlsafe_b64encode(cipher).decode("ascii")
        + "::"
        + base64.urlsafe_b64encode(mac).decode("ascii")
    )


def decrypt_webhook_url(stored_value: str) -> str:
    """Decrypt a previously encrypted webhook URL, verifying its authentication tag."""
    if not stored_value or not stored_value.startswith(_CIPHER_PREFIX):
        raise WebhookConfigError("Stored webhook secret has unrecognized format.")
    parts = stored_value[len(_CIPHER_PREFIX):].split("::")
    if len(parts) != 3:
        raise WebhookConfigError("Corrupted encrypted webhook payload.")
    nonce = base64.urlsafe_b64decode(parts[0].encode("ascii"))
    cipher = base64.urlsafe_b64decode(parts[1].encode("ascii"))
    mac = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    master = _derive_master_key()
    expected_mac = hmac.new(master, b"wh-auth::" + nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise WebhookConfigError("Webhook authentication tag mismatch.")
    stream = _keystream(master, nonce, len(cipher))
    return bytes(a ^ b for a, b in zip(cipher, stream)).decode("utf-8")


def mask_webhook_url(url: str) -> str:
    """Return a non-reversible masked representation hiding webhook secret tokens."""
    parsed = urlparse(str(url or "").strip())
    host = parsed.netloc.lower()
    path = parsed.path or ""
    tail = path[-4:] if len(path) >= 4 else "****"
    if host in _SLACK_HOSTS or "/services/" in path:
        return f"https://{host}/services/••••/••••{tail}"
    if host in _DISCORD_HOSTS or "/webhooks/" in path:
        return f"https://{host}/api/webhooks/••••/••••{tail}"
    return f"https://{host}/••••{tail}"


def _scrub_url_from_error(msg: Any) -> str:
    cleaned = re.sub(r"https?://[^\s'\"]+", "[REDACTED_WEBHOOK_URL]", str(msg or ""))
    return cleaned[:300]


def validate_webhook_url(
    url: str,
    channel_type: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Validate an HTTPS Slack or Discord incoming webhook URL and prevent SSRF.
    Returns ``(normalized_url, resolved_channel_type)``.
    """
    clean_url = str(url or "").strip()
    if not clean_url:
        raise WebhookConfigError("Webhook URL is required.")
    if len(clean_url) > 512:
        raise WebhookConfigError("Webhook URL exceeds 512 characters.")

    parsed = urlparse(clean_url)
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        raise WebhookConfigError("Webhook URL must use https:// with a valid host.")

    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    inferred_type: Optional[str] = None
    if host in _SLACK_HOSTS and path.startswith("/services/") and len(path) > len("/services/"):
        inferred_type = "slack"
    elif host in _DISCORD_HOSTS and path.startswith("/api/webhooks/") and len(path) > len("/api/webhooks/"):
        inferred_type = "discord"
    else:
        raise WebhookConfigError(
            "Webhook URL must target an official Slack (hooks.slack.com/services/...) "
            "or Discord (discord.com/api/webhooks/...) incoming webhook."
        )

    req_type = str(channel_type or "").strip().lower()
    if req_type:
        if req_type not in VALID_CHANNEL_TYPES:
            raise WebhookConfigError("channel_type must be 'slack' or 'discord'.")
        if req_type != inferred_type:
            raise WebhookConfigError(
                f"Selected channel type '{req_type}' does not match the {inferred_type} webhook URL."
            )

    return clean_url, inferred_type


def save_webhook_channel(
    *,
    webhook_url: Optional[str] = None,
    channel_type: Optional[str] = None,
    channel_label: str = "Campus Announcements",
    enabled: bool = True,
    updated_by: str = "admin",
    channel_id: str = DEFAULT_CHANNEL_ID,
) -> Dict[str, Any]:
    """
    Create or update the encrypted announcement webhook channel configuration.
    If ``webhook_url`` is omitted when updating an existing channel, keeps the
    existing encrypted URL while updating label/enabled state.
    """
    label = re.sub(r"\s+", " ", str(channel_label or "Campus Announcements")).strip()[:80] or "Campus Announcements"
    now = _utc_now_iso()

    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            "SELECT * FROM announcement_webhook_channels WHERE id = ?",
            (channel_id,),
        )
        existing = cursor.fetchone()

        if webhook_url and str(webhook_url).strip():
            clean_url, resolved_type = validate_webhook_url(webhook_url, channel_type)
            encrypted = encrypt_webhook_url(clean_url)
            masked = mask_webhook_url(clean_url)
        elif existing:
            resolved_type = str(existing["channel_type"])
            if channel_type and str(channel_type).strip().lower() != resolved_type:
                raise WebhookConfigError(
                    "Provide a new webhook URL when switching between Slack and Discord."
                )
            encrypted = str(existing["webhook_url_encrypted"])
            masked = str(existing["masked_url"])
        else:
            raise WebhookConfigError("Webhook URL is required when configuring a new channel.")

        cursor.execute(
            """
            INSERT INTO announcement_webhook_channels (
                id, channel_type, channel_label, webhook_url_encrypted,
                masked_url, enabled, updated_by, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                channel_type = excluded.channel_type,
                channel_label = excluded.channel_label,
                webhook_url_encrypted = excluded.webhook_url_encrypted,
                masked_url = excluded.masked_url,
                enabled = excluded.enabled,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
            """,
            (
                channel_id,
                resolved_type,
                label,
                encrypted,
                masked,
                1 if enabled else 0,
                str(updated_by or "admin")[:80],
                existing["created_at"] if existing else now,
                now,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT id, channel_type, channel_label, masked_url, enabled, updated_by, created_at, updated_at "
            "FROM announcement_webhook_channels WHERE id = ?",
            (channel_id,),
        )
        row = cursor.fetchone()

    return _serialize_channel(row)


def _serialize_channel(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "channel_type": row["channel_type"],
        "channel_label": row["channel_label"],
        "masked_url": row["masked_url"],
        "enabled": bool(row["enabled"]),
        "updated_by": row["updated_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_webhook_channel(channel_id: str = DEFAULT_CHANNEL_ID) -> Optional[Dict[str, Any]]:
    """Return public masked webhook settings (never exposes decrypted URL)."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            "SELECT id, channel_type, channel_label, masked_url, enabled, updated_by, created_at, updated_at "
            "FROM announcement_webhook_channels WHERE id = ?",
            (channel_id,),
        )
        row = cursor.fetchone()
    return _serialize_channel(row) if row else None


def delete_webhook_channel(channel_id: str = DEFAULT_CHANNEL_ID) -> bool:
    """Remove the configured announcement webhook channel."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute("DELETE FROM announcement_webhook_channels WHERE id = ?", (channel_id,))
        conn.commit()
        return cursor.rowcount > 0


def build_webhook_payload(
    channel_type: str,
    *,
    title: str,
    summary: str,
    link_url: Optional[str] = None,
    link_label: Optional[str] = None,
) -> Dict[str, Any]:
    """Build Slack Block Kit or Discord Embed JSON payload containing title, summary, and link."""
    clean_title = str(title or "Campus Announcement").strip()[:150]
    clean_summary = str(summary or "").strip()[:1000]
    clean_link = str(link_url or "").strip()
    label = str(link_label or "Open Portal").strip()[:80]
    link_line = f"\n<{clean_link}|{label}>" if clean_link else ""

    if channel_type == "slack":
        blocks: List[Dict[str, Any]] = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": clean_title[:150], "emoji": True},
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{clean_summary}{link_line}",
                },
            },
        ]
        plain = f"{clean_title}\n{clean_summary}" + (f"\n{label}: {clean_link}" if clean_link else "")
        return {"text": plain, "blocks": blocks}

    # Discord embed format
    embed: Dict[str, Any] = {
        "title": clean_title[:256],
        "description": clean_summary[:2000],
    }
    if clean_link:
        embed["url"] = clean_link
        embed["fields"] = [{"name": label, "value": clean_link, "inline": False}]
    content = f"**{clean_title}**\n{clean_summary}" + (f"\n{clean_link}" if clean_link else "")
    return {"content": content[:2000], "embeds": [embed]}


def _default_http_post(url: str, payload: Dict[str, Any], timeout: float) -> Tuple[int, str]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "AI-Campus-Placement-Agent-Webhook/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200) or 200
            return int(status), ""
    except urllib.error.HTTPError as http_err:
        return int(http_err.code), _scrub_url_from_error(str(http_err.reason or http_err))
    except Exception as exc:
        return 0, _scrub_url_from_error(str(exc))


def _record_delivery_attempt(
    *,
    delivery_id: str,
    announcement_id: str,
    channel_id: str,
    channel_type: str,
    is_test: bool,
    status: str,
    attempt_count: int,
    http_status: Optional[int],
    error_message: str,
    delivered_at: Optional[str],
) -> Dict[str, Any]:
    now = _utc_now_iso()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            """
            INSERT INTO announcement_webhook_deliveries (
                id, announcement_id, channel_id, channel_type, is_test,
                status, attempt_count, http_status, error_message,
                last_attempt_at, delivered_at, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(channel_id, announcement_id) DO UPDATE SET
                status = excluded.status,
                attempt_count = excluded.attempt_count,
                http_status = excluded.http_status,
                error_message = excluded.error_message,
                last_attempt_at = excluded.last_attempt_at,
                delivered_at = excluded.delivered_at
            """,
            (
                delivery_id,
                announcement_id,
                channel_id,
                channel_type,
                1 if is_test else 0,
                status,
                attempt_count,
                http_status,
                error_message[:300],
                now,
                delivered_at,
                now,
            ),
        )
        conn.commit()
        cursor.execute(
            "SELECT * FROM announcement_webhook_deliveries WHERE channel_id = ? AND announcement_id = ?",
            (channel_id, announcement_id),
        )
        row = cursor.fetchone()
    return dict(row)


def _deliver_with_retries(
    *,
    announcement_id: str,
    channel_id: str,
    channel_type: str,
    encrypted_url: str,
    payload: Dict[str, Any],
    is_test: bool = False,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    retry_delays: Tuple[float, ...] = DEFAULT_RETRY_DELAYS,
    http_sender: Optional[Callable[[str, Dict[str, Any], float], Tuple[int, str]]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
    starting_attempts: int = 0,
    delivery_id: Optional[str] = None,
) -> Dict[str, Any]:
    target_url = decrypt_webhook_url(encrypted_url)
    sender = http_sender or _default_http_post
    sleeper = sleep_fn or time.sleep

    attempts = max(1, int(max_attempts))
    total_attempts = starting_attempts
    last_status = 0
    last_error = ""
    did = delivery_id or f"whd_{uuid.uuid4().hex[:12]}"

    for idx in range(attempts):
        total_attempts += 1
        status_code, err_msg = sender(target_url, payload, DEFAULT_TIMEOUT_SECONDS)
        last_status = int(status_code or 0)
        last_error = _scrub_url_from_error(err_msg)

        if 200 <= last_status < 300:
            now = _utc_now_iso()
            return _record_delivery_attempt(
                delivery_id=did,
                announcement_id=announcement_id,
                channel_id=channel_id,
                channel_type=channel_type,
                is_test=is_test,
                status="delivered",
                attempt_count=total_attempts,
                http_status=last_status,
                error_message="",
                delivered_at=now,
            )

        logger.warning(
            "Webhook delivery failed for announcement=%s channel=%s attempt=%s status=%s error=%s",
            announcement_id,
            channel_id,
            total_attempts,
            last_status,
            last_error or f"HTTP {last_status}",
        )
        if idx < attempts - 1:
            delay = retry_delays[min(idx, len(retry_delays) - 1)] if retry_delays else 0
            if delay > 0:
                sleeper(delay)

    return _record_delivery_attempt(
        delivery_id=did,
        announcement_id=announcement_id,
        channel_id=channel_id,
        channel_type=channel_type,
        is_test=is_test,
        status="failed",
        attempt_count=total_attempts,
        http_status=last_status or None,
        error_message=last_error or f"Webhook responded with HTTP {last_status}",
        delivered_at=None,
    )


def dispatch_announcement_to_webhooks(
    announcement: Dict[str, Any],
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    retry_delays: Tuple[float, ...] = DEFAULT_RETRY_DELAYS,
    http_sender: Optional[Callable[[str, Dict[str, Any], float], Tuple[int, str]]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> List[Dict[str, Any]]:
    """
    Post an active announcement once per configured enabled channel.
    Skips inactive announcements and skips channels that already delivered the same announcement_id.
    """
    if not announcement or not announcement.get("id") or not announcement.get("is_active", True):
        return []

    ann_id = str(announcement["id"])
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            "SELECT * FROM announcement_webhook_channels WHERE enabled = 1"
        )
        channels = cursor.fetchall()

    if not channels:
        return []

    sev = str(announcement.get("severity") or "info").lower()
    prefix = "[Urgent] " if sev == "warning" else "[Notice] "
    title = f"{prefix}Campus Announcement"
    summary = str(announcement.get("text") or "")
    link_url = announcement.get("link_url") or None
    link_label = announcement.get("link_label") or "View Announcement"

    results: List[Dict[str, Any]] = []
    for ch in channels:
        cid = str(ch["id"])
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM announcement_webhook_deliveries WHERE channel_id = ? AND announcement_id = ?",
                (cid, ann_id),
            )
            existing_del = cursor.fetchone()

        if existing_del and existing_del["status"] == "delivered":
            rec = dict(existing_del)
            rec["already_delivered"] = True
            results.append(rec)
            continue

        payload = build_webhook_payload(
            str(ch["channel_type"]),
            title=title,
            summary=summary,
            link_url=link_url,
            link_label=link_label,
        )
        rec = _deliver_with_retries(
            announcement_id=ann_id,
            channel_id=cid,
            channel_type=str(ch["channel_type"]),
            encrypted_url=str(ch["webhook_url_encrypted"]),
            payload=payload,
            is_test=False,
            max_attempts=max_attempts,
            retry_delays=retry_delays,
            http_sender=http_sender,
            sleep_fn=sleep_fn,
            starting_attempts=int(existing_del["attempt_count"]) if existing_del else 0,
            delivery_id=str(existing_del["id"]) if existing_del else None,
        )
        results.append(rec)

    return results


def send_test_webhook_message(
    *,
    channel_id: str = DEFAULT_CHANNEL_ID,
    base_url: str = "",
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    retry_delays: Tuple[float, ...] = DEFAULT_RETRY_DELAYS,
    http_sender: Optional[Callable[[str, Dict[str, Any], float], Tuple[int, str]]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> Dict[str, Any]:
    """Send a test notification to the configured Slack/Discord announcement channel."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            "SELECT * FROM announcement_webhook_channels WHERE id = ?",
            (channel_id,),
        )
        ch = cursor.fetchone()

    if not ch:
        raise WebhookConfigError("No announcement webhook channel configured yet.")

    test_id = f"test_{uuid.uuid4().hex[:10]}"
    link = f"{base_url.rstrip('/')}/admin/announcements" if base_url else None
    payload = build_webhook_payload(
        str(ch["channel_type"]),
        title="[Test] Campus Announcements Webhook Connected",
        summary="This is a verification message from AI Campus Placement Agent.",
        link_url=link,
        link_label="Open Announcements Portal",
    )
    return _deliver_with_retries(
        announcement_id=test_id,
        channel_id=str(ch["id"]),
        channel_type=str(ch["channel_type"]),
        encrypted_url=str(ch["webhook_url_encrypted"]),
        payload=payload,
        is_test=True,
        max_attempts=max_attempts,
        retry_delays=retry_delays,
        http_sender=http_sender,
        sleep_fn=sleep_fn,
    )


def retry_failed_deliveries(
    *,
    delivery_id: Optional[str] = None,
    max_attempts: int = 1,
    retry_delays: Tuple[float, ...] = DEFAULT_RETRY_DELAYS,
    http_sender: Optional[Callable[[str, Dict[str, Any], float], Tuple[int, str]]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
) -> List[Dict[str, Any]]:
    """Retry one failed delivery (by id) or all failed non-test announcement deliveries."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        if delivery_id:
            cursor.execute(
                "SELECT * FROM announcement_webhook_deliveries WHERE id = ?",
                (delivery_id,),
            )
        else:
            cursor.execute(
                "SELECT * FROM announcement_webhook_deliveries WHERE status = 'failed' AND is_test = 0 "
                "ORDER BY created_at DESC LIMIT 20"
            )
        failed_rows = cursor.fetchall()

    results: List[Dict[str, Any]] = []
    for row in failed_rows:
        if row["status"] == "delivered":
            results.append(dict(row))
            continue
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM announcement_webhook_channels WHERE id = ?",
                (row["channel_id"],),
            )
            ch = cursor.fetchone()
            cursor.execute(
                "SELECT id, text, severity, link_url, link_label FROM announcements WHERE id = ?",
                (row["announcement_id"],),
            )
            ann = cursor.fetchone() if not row["is_test"] else None

        if not ch:
            continue

        if row["is_test"]:
            payload = build_webhook_payload(
                str(ch["channel_type"]),
                title="[Test] Campus Announcements Webhook Connected",
                summary="Retrying test webhook delivery from AI Campus Placement Agent.",
            )
        elif ann:
            sev = str(ann["severity"] or "info").lower()
            prefix = "[Urgent] " if sev == "warning" else "[Notice] "
            payload = build_webhook_payload(
                str(ch["channel_type"]),
                title=f"{prefix}Campus Announcement",
                summary=str(ann["text"] or ""),
                link_url=ann["link_url"],
                link_label=ann["link_label"] or "View Announcement",
            )
        else:
            continue

        results.append(
            _deliver_with_retries(
                announcement_id=str(row["announcement_id"]),
                channel_id=str(row["channel_id"]),
                channel_type=str(ch["channel_type"]),
                encrypted_url=str(ch["webhook_url_encrypted"]),
                payload=payload,
                is_test=bool(row["is_test"]),
                max_attempts=max_attempts,
                retry_delays=retry_delays,
                http_sender=http_sender,
                sleep_fn=sleep_fn,
                starting_attempts=int(row["attempt_count"] or 0),
                delivery_id=str(row["id"]),
            )
        )
    return results


def list_webhook_deliveries(limit: int = 20) -> List[Dict[str, Any]]:
    """Return recent webhook delivery records ordered newest first."""
    cap = max(1, min(int(limit or 20), 100))
    with get_db_connection() as conn:
        cursor = conn.cursor()
        _ensure_webhook_tables(cursor)
        cursor.execute(
            "SELECT * FROM announcement_webhook_deliveries ORDER BY created_at DESC LIMIT ?",
            (cap,),
        )
        rows = cursor.fetchall()
    return [dict(r) for r in rows]
