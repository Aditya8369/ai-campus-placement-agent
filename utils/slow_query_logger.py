"""
utils/slow_query_logger.py
Slow Database Query Logging & Monitoring Service (#926).

Provides privacy-safe slow query detection and logging:
- Off by default (SLOW_QUERY_LOGGING_ENABLED = False).
- Configurable threshold in milliseconds (SLOW_QUERY_THRESHOLD_MS).
- STRICT PRIVACY GUARANTEE:
  Logs only the query shape / template (e.g., SELECT ... WHERE student_id = ?).
  NEVER logs or captures parameter values, protecting student PII, credentials,
  and sensitive resume content from log leakage.
"""

from __future__ import annotations

import collections
import datetime as dt
import logging
from typing import Any, Dict, List, Optional

import config

logger = logging.getLogger(__name__)

# In-memory circular buffer for recent slow queries (useful for testing & admin diagnostics)
_MAX_BUFFER_SIZE = 100
_recent_slow_queries: collections.deque[Dict[str, Any]] = collections.deque(
    maxlen=_MAX_BUFFER_SIZE
)


def is_slow_query_logging_enabled() -> bool:
    """Returns whether slow query logging is currently active."""
    return bool(getattr(config, "SLOW_QUERY_LOGGING_ENABLED", False))


def get_slow_query_threshold_ms() -> float:
    """Returns the configured slow query threshold in milliseconds."""
    return float(getattr(config, "SLOW_QUERY_THRESHOLD_MS", 100.0))


def normalize_query_shape(sql: str) -> str:
    """
    Normalizes SQL statement whitespace into a clean, single-line query shape.
    Preserves SQL statement structure and parameter placeholders (e.g. ?).
    """
    if not sql:
        return ""
    return " ".join(str(sql).strip().split())


def record_slow_query(
    sql: str,
    duration_ms: float,
) -> Optional[Dict[str, Any]]:
    """
    Evaluates query duration and emits a structured log if it meets or exceeds
    the configured threshold.

    Strict Privacy Guarantee:
    - Never receives or logs parameter values.
    - Only logs the normalized SQL query shape.
    """
    if not is_slow_query_logging_enabled():
        return None

    threshold_ms = get_slow_query_threshold_ms()
    dur = max(0.0, float(duration_ms))

    if dur < threshold_ms:
        return None

    query_shape = normalize_query_shape(sql)
    entry = {
        "query_shape": query_shape,
        "duration_ms": round(dur, 2),
        "threshold_ms": round(threshold_ms, 2),
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
    }

    _recent_slow_queries.append(entry)

    logger.warning(
        "[SLOW QUERY] %.2fms (threshold: %.2fms) | %s",
        dur,
        threshold_ms,
        query_shape,
    )
    return entry


def get_recent_slow_queries() -> List[Dict[str, Any]]:
    """Returns a list of captured slow query records from the in-memory buffer."""
    return list(_recent_slow_queries)


def clear_recent_slow_queries() -> None:
    """Clears the in-memory slow query records (primarily for test isolation)."""
    _recent_slow_queries.clear()
