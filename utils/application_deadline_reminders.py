"""Application deadline reminder filtering and urgency helpers."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, Iterable, List, Optional

from utils.utc_datetime import parse_utc_timestamp, utc_today


def get_upcoming_deadline_reminders(
    applications: Iterable[Dict[str, Any]],
    within_days: int = 7,
    today: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """Return applications whose deadline is within `within_days` days."""
    ref_date = today or utc_today()
    reminders: List[Dict[str, Any]] = []
    for app in applications or []:
        raw_deadline = str(app.get("deadline") or "").strip()
        if not raw_deadline:
            continue
        parsed_due = parse_utc_timestamp(raw_deadline)
        if parsed_due is None:
            continue
        due = parsed_due.date()
        days_left = (due - ref_date).days
        if 0 <= days_left <= within_days:
            item = dict(app)
            item["days_left"] = days_left
            reminders.append(item)
    return sorted(reminders, key=lambda x: x["days_left"])
