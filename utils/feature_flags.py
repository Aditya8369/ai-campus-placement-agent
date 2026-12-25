"""Lightweight feature-flag evaluation helper with deterministic rollout.

Supports kill-switching and percentage-based per-user gradual rollouts.
"""

from __future__ import annotations

import hashlib
from typing import Dict


def is_flag_enabled(
    flag_name: str,
    enabled: bool,
    rollout_pct: int = 100,
    user_id: str = "",
) -> bool:
    """Evaluate whether a feature flag is enabled for a given user."""
    if not enabled:
        return False
    pct = max(0, min(100, int(rollout_pct)))
    if pct >= 100:
        return True
    if pct <= 0:
        return False
    bucket_raw = f"{flag_name.strip().lower()}:{user_id.strip()}"
    bucket = int(hashlib.sha256(bucket_raw.encode("utf-8")).hexdigest()[:8], 16) % 100
    return bucket < pct
