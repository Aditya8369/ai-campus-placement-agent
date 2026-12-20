"""
Centralized UTC Datetime & Display Conversion Utilities (#2312)
==============================================================
Provides one authoritative helper module replacing deprecated ``datetime.utcnow()``
and inconsistent naive ``datetime.now()`` calls:
  - ``utc_now()`` returns ``datetime.now(timezone.utc)`` (tz-aware UTC).
  - ``utc_now_iso()`` returns an ISO-8601 UTC string for persistence/exports.
  - ``parse_utc_datetime()`` / ``parse_utc_timestamp()`` parse both new ISO-8601
    UTC strings and legacy stored naive/offset SQL/ISO timestamps into UTC-aware
    datetimes so comparisons never mix naive and aware values.
  - ``convert_utc_for_display()`` / ``reference_date_for_timezone()`` convert UTC
    timestamps to explicit IANA display timezones at display or streak/deadline
    evaluation boundaries, handling midnight rollovers and DST shifts cleanly.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Optional, Tuple
from zoneinfo import ZoneInfo

try:
    from dateutil import parser as _dateutil_parser
except ImportError:  # pragma: no cover
    _dateutil_parser = None  # type: ignore[assignment]

UTC = dt.timezone.utc


def utc_now() -> dt.datetime:
    """Return the current timezone-aware UTC datetime via ``datetime.now(timezone.utc)``."""
    return dt.datetime.now(UTC)


def utc_now_iso() -> str:
    """Return the current UTC instant formatted as an ISO-8601 UTC string."""
    return utc_now().isoformat()


def utc_today() -> dt.date:
    """Return the current calendar date in UTC."""
    return utc_now().date()


def ensure_utc_datetime(val: dt.datetime) -> dt.datetime:
    """Normalize a ``datetime`` instance (naive or offset-aware) into UTC-aware."""
    if val.tzinfo is None:
        return val.replace(tzinfo=UTC)
    return val.astimezone(UTC)


def parse_utc_datetime(val: Any) -> Tuple[Optional[dt.datetime], bool]:
    """
    Parse any stored database/API timestamp into a UTC-aware ``datetime``.

    Supports:
    - Aware ISO-8601 strings (``+00:00``, ``Z``, ``+05:30``, ``-04:00``, etc.)
    - Legacy naive ISO/SQL strings written by older ``utcnow()`` or ``CURRENT_TIMESTAMP``
      (``YYYY-MM-DD HH:MM:SS[.ffffff]``, ``YYYY-MM-DDTHH:MM:SS[.ffffff]``)
    - Date-only strings (``YYYY-MM-DD``, ``DD/MM/YYYY``) -> midnight UTC with ``has_time=False``
    - Compact iCalendar UTC strings (``YYYYMMDDTHHMMSSZ``)
    - Numeric UNIX epoch timestamps (``int`` / ``float``)
    - Native ``datetime.datetime`` and ``datetime.date`` objects

    Returns:
        ``(utc_aware_datetime_or_none, has_time_component)``
    """
    if val is None or val == "":
        return None, False

    if isinstance(val, dt.datetime):
        return ensure_utc_datetime(val), True

    if isinstance(val, dt.date):
        return dt.datetime(val.year, val.month, val.day, tzinfo=UTC), False

    if isinstance(val, (int, float)) and not isinstance(val, bool):
        try:
            return dt.datetime.fromtimestamp(float(val), tz=UTC), True
        except (ValueError, OverflowError, OSError):
            return None, False

    text = str(val).strip()
    if not text:
        return None, False

    # Date-only ISO string (YYYY-MM-DD)
    if len(text) == 10 and text.count("-") == 2:
        try:
            parsed_d = dt.date.fromisoformat(text)
            return dt.datetime(parsed_d.year, parsed_d.month, parsed_d.day, tzinfo=UTC), False
        except ValueError:
            pass

    # Standard Python 3.11+ ISO-8601 parser (handles trailing Z and ±HH:MM offsets)
    try:
        parsed_iso = dt.datetime.fromisoformat(text)
        has_time = any(sep in text for sep in ("T", "t", " ", ":"))
        return ensure_utc_datetime(parsed_iso), has_time
    except ValueError:
        pass

    # Compact / legacy explicit formats
    for fmt, has_time in (
        ("%Y%m%dT%H%M%SZ", True),
        ("%Y-%m-%d %H:%M:%S.%f", True),
        ("%Y-%m-%d %H:%M:%S", True),
        ("%Y-%m-%d %H:%M", True),
        ("%Y-%m-%dT%H:%M:%S.%fZ", True),
        ("%Y-%m-%dT%H:%M:%SZ", True),
        ("%Y-%m-%dT%H:%M", True),
        ("%d/%m/%Y %H:%M:%S", True),
        ("%d/%m/%Y", False),
    ):
        try:
            parsed = dt.datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=UTC), has_time
        except ValueError:
            continue

    if _dateutil_parser is not None:
        try:
            parsed_du = _dateutil_parser.parse(text)
            return ensure_utc_datetime(parsed_du), True
        except (ValueError, TypeError, OverflowError):
            pass

    return None, False


def parse_utc_timestamp(val: Any) -> Optional[dt.datetime]:
    """Convenience wrapper returning just the UTC-aware ``datetime`` (or ``None``)."""
    parsed, _ = parse_utc_datetime(val)
    return parsed


def to_iso_utc(val: Any) -> Optional[str]:
    """Convert any supported timestamp/date value into an ISO-8601 UTC string."""
    parsed = parse_utc_timestamp(val)
    return parsed.isoformat() if parsed is not None else None


def resolve_tzinfo(timezone_name: Optional[str] = None) -> Tuple[dt.tzinfo, str]:
    """Resolve an IANA timezone name into ``(tzinfo, canonical_name)`` with UTC fallback."""
    clean = (timezone_name or "").strip()
    if not clean or clean.upper() in ("UTC", "GMT", "ETC/UTC"):
        return UTC, "UTC"
    if clean.upper() in ("IST", "ASIA/KOLKATA", "ASIA/CALCUTTA"):
        try:
            return ZoneInfo("Asia/Kolkata"), "Asia/Kolkata"
        except Exception:
            return dt.timezone(dt.timedelta(hours=5, minutes=30), name="IST"), "Asia/Kolkata"
    try:
        return ZoneInfo(clean), clean
    except Exception:
        return UTC, "UTC"


def convert_utc_for_display(
    val: Any,
    timezone_name: Optional[str] = None,
) -> Optional[dt.datetime]:
    """
    Convert a stored UTC timestamp/ISO-8601 value into an explicit display timezone.
    Storage remains UTC; this helper is invoked only when rendering/displaying.
    """
    utc_dt = parse_utc_timestamp(val)
    if utc_dt is None:
        return None
    tz_obj, _ = resolve_tzinfo(timezone_name)
    return utc_dt.astimezone(tz_obj)


def reference_date_for_timezone(
    now_utc: Optional[Any] = None,
    timezone_name: Optional[str] = None,
) -> dt.date:
    """
    Resolve the calendar date corresponding to ``now_utc`` (defaults to ``utc_now()``)
    in ``timezone_name`` across midnight and DST transitions.
    """
    base_dt = parse_utc_timestamp(now_utc) if now_utc is not None else utc_now()
    if base_dt is None:
        base_dt = utc_now()
    tz_obj, _ = resolve_tzinfo(timezone_name)
    return base_dt.astimezone(tz_obj).date()


def compare_utc_timestamps(left: Any, right: Any) -> int:
    """
    Safely compare two timestamps (aware, naive legacy, ISO-8601, or mixed offsets)
    in UTC without raising ``TypeError``. Returns ``-1``, ``0``, or ``1``.
    """
    left_dt = parse_utc_timestamp(left)
    right_dt = parse_utc_timestamp(right)
    if left_dt is None or right_dt is None:
        raise ValueError(f"Cannot compare invalid timestamps: left={left!r}, right={right!r}")
    if left_dt < right_dt:
        return -1
    if left_dt > right_dt:
        return 1
    return 0
