"""Freshness tracking for status-page health check results.

Distinguishes current, stale, and unavailable health check results so a
failed or delayed refresh never silently appears as a current healthy status.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, Optional


DEFAULT_STALE_AFTER_SECONDS = 120


@dataclass(frozen=True)
class HealthFreshnessResult:
    """Freshness-annotated status-page health result."""

    freshness: str  # "current", "stale", "unavailable"
    is_healthy: bool
    last_checked_at: Optional[float]
    age_seconds: Optional[int]
    refresh_failed: bool
    status_label: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize freshness result for status-page rendering."""
        return {
            "freshness": self.freshness,
            "is_healthy": self.is_healthy,
            "last_checked_at": self.last_checked_at,
            "age_seconds": self.age_seconds,
            "refresh_failed": self.refresh_failed,
            "status_label": self.status_label,
        }


def evaluate_health_freshness(
    last_checked_at: Optional[float],
    last_healthy: Optional[bool],
    refresh_failed: bool = False,
    stale_after_seconds: int = DEFAULT_STALE_AFTER_SECONDS,
    now: Optional[float] = None,
) -> HealthFreshnessResult:
    """Classify a health check result as current, stale, or unavailable."""
    if last_checked_at is None or last_healthy is None:
        return HealthFreshnessResult(
            freshness="unavailable",
            is_healthy=False,
            last_checked_at=None,
            age_seconds=None,
            refresh_failed=refresh_failed,
            status_label="Health status unavailable.",
        )

    current_time = float(now if now is not None else time.time())
    age = max(0, int(current_time - float(last_checked_at)))
    is_stale = refresh_failed or age > stale_after_seconds

    if is_stale:
        reason = "refresh failed" if refresh_failed else f"{age}s old"
        return HealthFreshnessResult(
            freshness="stale",
            is_healthy=bool(last_healthy),
            last_checked_at=float(last_checked_at),
            age_seconds=age,
            refresh_failed=refresh_failed,
            status_label=f"Stale ({reason}): last known status was {'healthy' if last_healthy else 'degraded'}.",
        )

    return HealthFreshnessResult(
        freshness="current",
        is_healthy=bool(last_healthy),
        last_checked_at=float(last_checked_at),
        age_seconds=age,
        refresh_failed=False,
        status_label=f"Current ({age}s ago): {'healthy' if last_healthy else 'degraded'}.",
    )
