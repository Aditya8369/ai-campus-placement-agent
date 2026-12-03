import hashlib
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from config import Config


def _normalize_text(text: str) -> str:
    """Normalizes whitespace so minor formatting differences produce consistent hashes."""
    return " ".join((text or "").strip().split())


def _canonical_options(options: Optional[Dict[str, Any]]) -> str:
    """Produces a deterministic JSON representation of selected analysis options."""
    safe_options = options or {}
    return json.dumps(safe_options, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def build_analysis_cache_key(
    user_id: str,
    extracted_text: str,
    selected_options: Optional[Dict[str, Any]] = None,
    prompt_version: Optional[str] = None,
) -> str:
    """
    Builds a deterministic SHA-256 cache key scoped strictly to `user_id` from:
      - user_id (prevents any cross-user cache sharing)
      - normalized extracted resume text
      - selected options (company, target_role, job_description, redact_pii, etc.)
      - active prompt_version
    """
    clean_user = (user_id or "").strip()
    if not clean_user:
        raise ValueError("A non-empty user_id is required to build an isolated cache key.")

    active_version = str(
        prompt_version or getattr(Config, "PROMPT_VERSION", "2026.12.1")
    ).strip()

    payload_to_hash = "|".join(
        [
            f"user:{clean_user}",
            f"prompt_version:{active_version}",
            f"text:{_normalize_text(extracted_text)}",
            f"options:{_canonical_options(selected_options)}",
        ]
    )
    digest = hashlib.sha256(payload_to_hash.encode("utf-8")).hexdigest()
    return f"acache:{active_version}:{digest}"


def _get_cache_conn(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_db = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(target_db) or ".", exist_ok=True)
    conn = sqlite3.connect(target_db)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS analysis_cache (
            cache_key TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            prompt_version TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_analysis_cache_user_ver ON analysis_cache(user_id, prompt_version)"
    )
    return conn


def purge_stale_or_expired_entries(
    active_prompt_version: Optional[str] = None,
    db_path: Optional[str] = None,
) -> int:
    """
    Automatically invalidates and removes entries that are either:
      1. Past their `expires_at` timestamp, OR
      2. Bound to an outdated `prompt_version`.
    """
    current_version = str(
        active_prompt_version or getattr(Config, "PROMPT_VERSION", "2026.12.1")
    ).strip()
    now_iso = datetime.now(timezone.utc).isoformat()

    conn = _get_cache_conn(db_path)
    try:
        cursor = conn.execute(
            """
            DELETE FROM analysis_cache
            WHERE expires_at <= ? OR prompt_version != ?
            """,
            (now_iso, current_version),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def get_cached_analysis(
    user_id: str,
    extracted_text: str,
    selected_options: Optional[Dict[str, Any]] = None,
    prompt_version: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Retrieves a valid, unexpired cached analysis for `user_id` matching the exact
    extracted text, selected options, and current prompt version.
    Never returns entries belonging to another user.
    """
    if not getattr(Config, "ANALYSIS_CACHE_ENABLED", True):
        return None

    clean_user = (user_id or "").strip()
    if not clean_user:
        return None

    active_version = str(
        prompt_version or getattr(Config, "PROMPT_VERSION", "2026.12.1")
    ).strip()
    cache_key = build_analysis_cache_key(
        user_id=clean_user,
        extracted_text=extracted_text,
        selected_options=selected_options,
        prompt_version=active_version,
    )

    now = datetime.now(timezone.utc)
    conn = _get_cache_conn(db_path)
    try:
        # Automatically invalidate expired rows and any entries from a previous prompt_version
        conn.execute(
            "DELETE FROM analysis_cache WHERE expires_at <= ? OR prompt_version != ?",
            (now.isoformat(), active_version),
        )
        conn.commit()

        row = conn.execute(
            """
            SELECT result_json, created_at, expires_at, prompt_version
            FROM analysis_cache
            WHERE cache_key = ? AND user_id = ? AND prompt_version = ?
            """,
            (cache_key, clean_user, active_version),
        ).fetchone()

        if not row:
            return None

        expires_at = datetime.fromisoformat(row["expires_at"])
        if expires_at <= now:
            conn.execute("DELETE FROM analysis_cache WHERE cache_key = ?", (cache_key,))
            conn.commit()
            return None

        payload = json.loads(row["result_json"])
        payload["_cache"] = {
            "hit": True,
            "cache_key": cache_key,
            "prompt_version": row["prompt_version"],
            "created_at": row["created_at"],
            "expires_at": row["expires_at"],
        }
        return payload
    finally:
        conn.close()


def set_cached_analysis(
    user_id: str,
    extracted_text: str,
    selected_options: Optional[Dict[str, Any]],
    result_payload: Dict[str, Any],
    prompt_version: Optional[str] = None,
    ttl_seconds: Optional[int] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Stores or overwrites a user-scoped cached analysis with an explicit TTL expiry.
    """
    if not getattr(Config, "ANALYSIS_CACHE_ENABLED", True):
        return result_payload

    clean_user = (user_id or "").strip()
    if not clean_user:
        raise ValueError("Cannot cache analysis without a valid user_id.")

    active_version = str(
        prompt_version or getattr(Config, "PROMPT_VERSION", "2026.12.1")
    ).strip()
    ttl = int(
        ttl_seconds
        if ttl_seconds is not None
        else getattr(Config, "ANALYSIS_CACHE_TTL_SECONDS", 86400)
    )

    cache_key = build_analysis_cache_key(
        user_id=clean_user,
        extracted_text=extracted_text,
        selected_options=selected_options,
        prompt_version=active_version,
    )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=max(1, ttl))

    clean_payload = {k: v for k, v in result_payload.items() if k != "_cache"}

    conn = _get_cache_conn(db_path)
    try:
        conn.execute(
            """
            INSERT INTO analysis_cache (
                cache_key, user_id, prompt_version, result_json, created_at, expires_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                result_json = excluded.result_json,
                prompt_version = excluded.prompt_version,
                created_at = excluded.created_at,
                expires_at = excluded.expires_at
            """,
            (
                cache_key,
                clean_user,
                active_version,
                json.dumps(clean_payload, ensure_ascii=False),
                now.isoformat(),
                expires_at.isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    enriched = dict(clean_payload)
    enriched["_cache"] = {
        "hit": False,
        "cache_key": cache_key,
        "prompt_version": active_version,
        "created_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
    }
    return enriched