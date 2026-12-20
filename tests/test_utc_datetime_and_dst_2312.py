"""
Tests for Issue #2312: Centralized UTC Datetime Helper, ISO-8601 UTC Storage,
Legacy Timestamp Parsing, Midnight Boundaries, and Daylight Saving Time (DST).
"""

import ast
import datetime as dt
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        _mod = types.ModuleType("dotenv")
        _mod.load_dotenv = lambda *a, **k: False
        sys.modules["dotenv"] = _mod

from utils.application_deadline_reminders import get_upcoming_deadline_reminders  # noqa: E402
from utils.formatters import format_datetime_ist  # noqa: E402
from utils.streak_grace_service import calculate_streak_with_grace  # noqa: E402
from utils.utc_datetime import (  # noqa: E402
    UTC,
    compare_utc_timestamps,
    convert_utc_for_display,
    parse_utc_datetime,
    parse_utc_timestamp,
    reference_date_for_timezone,
    to_iso_utc,
    utc_now,
    utc_now_iso,
)


class TestUtcDatetimeHelperAndDst2312(unittest.TestCase):
    def test_single_helper_produces_tz_aware_utc_iso_strings(self) -> None:
        now = utc_now()
        self.assertIsNotNone(now.tzinfo)
        self.assertEqual(now.tzinfo, UTC)
        self.assertEqual(now.utcoffset(), dt.timedelta(0))

        iso = utc_now_iso()
        self.assertTrue(iso.endswith("+00:00"))
        reparsed = dt.datetime.fromisoformat(iso)
        self.assertEqual(reparsed.tzinfo, dt.timezone.utc)

        # Verify patched utc_now propagates cleanly into consumers
        fixed_utc = dt.datetime(2026, 7, 15, 18, 0, 0, tzinfo=dt.timezone.utc)
        with patch("utils.utc_datetime.dt") as fake_dt:
            fake_dt.datetime.now.return_value = fixed_utc
            fake_dt.timezone.utc = dt.timezone.utc
            self.assertEqual(utc_now(), fixed_utc)
            fake_dt.datetime.now.assert_called_once_with(dt.timezone.utc)

    def test_zero_deprecated_utcnow_or_naive_now_calls_in_repository(self) -> None:
        scan_roots = (
            "app.py",
            "config.py",
            "routes",
            "utils",
            "agents",
            "blueprints",
            "services",
            "analyzers",
            "scripts",
        )
        violations = []
        for root_entry in scan_roots:
            p = REPO_ROOT / root_entry
            files = [p] if p.is_file() else sorted(p.rglob("*.py"))
            for fp in files:
                if "__pycache__" in fp.parts:
                    continue
                if fp.name == "utc_datetime.py":
                    # Central helper delegates directly to datetime.now(UTC)
                    continue
                src = fp.read_text(encoding="utf-8", errors="ignore")
                try:
                    tree = ast.parse(src, filename=str(fp))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        if node.func.attr in ("utcnow", "utcfromtimestamp"):
                            violations.append(f"{fp.relative_to(REPO_ROOT)}:{node.lineno}: .{node.func.attr}()")
                        elif node.func.attr == "now" and not node.args and not node.keywords:
                            val = node.func.value
                            if (
                                (isinstance(val, ast.Name) and val.id in ("datetime", "dt"))
                                or (isinstance(val, ast.Attribute) and val.attr == "datetime")
                            ):
                                violations.append(f"{fp.relative_to(REPO_ROOT)}:{node.lineno}: naive .now()")

        self.assertEqual(violations, [], f"Found deprecated/naive datetime calls: {violations}")

    def test_existing_stored_values_parse_accurately_and_compare_safely(self) -> None:
        # Equal instant stored across legacy naive SQL, naive ISO, Z, +00:00, IST, EST, and compact iCal
        expected = dt.datetime(2026, 11, 15, 18, 45, 0, tzinfo=dt.timezone.utc)
        legacy_and_modern = [
            "2026-11-15 18:45:00",
            "2026-11-15T18:45:00",
            "2026-11-15T18:45:00Z",
            "2026-11-15T18:45:00+00:00",
            "2026-11-16T00:15:00+05:30",
            "2026-11-15T13:45:00-05:00",
            "20261115T184500Z",
            dt.datetime(2026, 11, 15, 18, 45, 0),  # naive datetime
            expected,
        ]
        for raw in legacy_and_modern:
            parsed = parse_utc_timestamp(raw)
            self.assertEqual(parsed, expected, f"Mismatch for {raw!r}")
            self.assertEqual(compare_utc_timestamps(raw, expected), 0)
            self.assertEqual(to_iso_utc(raw), "2026-11-15T18:45:00+00:00")

        # Date-only legacy strings preserve has_time=False and normalize to midnight UTC
        date_dt, has_time = parse_utc_datetime("2026-11-15")
        self.assertFalse(has_time)
        self.assertEqual(date_dt, dt.datetime(2026, 11, 15, 0, 0, 0, tzinfo=dt.timezone.utc))

        # Mixed comparisons across midnight UTC vs local offsets never raise TypeError
        self.assertEqual(compare_utc_timestamps("2026-11-15 23:59:59", "2026-11-16T00:00:01Z"), -1)
        self.assertEqual(compare_utc_timestamps("2026-11-16T00:00:01+00:00", "2026-11-15 23:59:59"), 1)

    def test_conversion_happens_only_for_display_across_midnight(self) -> None:
        utc_ts = "2026-11-15T19:00:00+00:00"
        # Same instant is Nov 16 00:30 AM in IST (+05:30), Nov 15 2:00 PM in EST (-05:00)
        ist_dt = convert_utc_for_display(utc_ts, "Asia/Kolkata")
        est_dt = convert_utc_for_display(utc_ts, "America/New_York")
        self.assertIsNotNone(ist_dt)
        self.assertIsNotNone(est_dt)
        self.assertEqual((ist_dt.year, ist_dt.month, ist_dt.day, ist_dt.hour, ist_dt.minute), (2026, 11, 16, 0, 30))
        self.assertEqual((est_dt.year, est_dt.month, est_dt.day, est_dt.hour, est_dt.minute), (2026, 11, 15, 14, 0))

        display_ist = format_datetime_ist(utc_ts, tz_name="Asia/Kolkata")
        self.assertIn("16 Nov 2026", display_ist)
        self.assertIn("12:30 AM", display_ist)

        # Calendar date reference around IST midnight (18:29 UTC -> Nov 15, 18:31 UTC -> Nov 16)
        self.assertEqual(
            reference_date_for_timezone("2026-11-15T18:29:00Z", "Asia/Kolkata"),
            dt.date(2026, 11, 15),
        )
        self.assertEqual(
            reference_date_for_timezone("2026-11-15T18:31:00Z", "Asia/Kolkata"),
            dt.date(2026, 11, 16),
        )

    def test_daylight_saving_spring_forward_and_fall_back_boundaries(self) -> None:
        # 1. US Spring Forward (America/New_York): 2026-03-08 02:00 EST -> 03:00 EDT
        pre_spring = "2026-03-08T06:59:00+00:00"   # 01:59 EST (-05:00)
        post_spring = "2026-03-08T07:01:00+00:00"  # 03:01 EDT (-04:00)

        pre_local = convert_utc_for_display(pre_spring, "America/New_York")
        post_local = convert_utc_for_display(post_spring, "America/New_York")
        self.assertEqual((pre_local.hour, pre_local.minute), (1, 59))
        self.assertEqual(pre_local.utcoffset(), dt.timedelta(hours=-5))
        self.assertEqual((post_local.hour, post_local.minute), (3, 1))
        self.assertEqual(post_local.utcoffset(), dt.timedelta(hours=-4))
        # Elapsed UTC difference is strictly 2 minutes even though wall clock jumped 62 minutes
        self.assertEqual(
            parse_utc_timestamp(post_spring) - parse_utc_timestamp(pre_spring),
            dt.timedelta(minutes=2),
        )
        # Near local midnight on DST spring-forward night: 04:30 UTC on Mar 9 is 00:30 EDT Mar 9,
        # whereas 03:59 UTC on Mar 9 is 23:59 EDT Mar 8!
        self.assertEqual(
            reference_date_for_timezone("2026-03-09T03:59:00Z", "America/New_York"),
            dt.date(2026, 3, 8),
        )
        self.assertEqual(
            reference_date_for_timezone("2026-03-09T04:01:00Z", "America/New_York"),
            dt.date(2026, 3, 9),
        )

        # 2. US Fall Back (America/New_York): 2026-11-01 02:00 EDT -> 01:00 EST (repeated 01:xx hour)
        first_one_thirty = "2026-11-01T05:30:00+00:00"   # 01:30 EDT (-04:00)
        second_one_thirty = "2026-11-01T06:30:00+00:00"  # 01:30 EST (-05:00)
        disp_1 = convert_utc_for_display(first_one_thirty, "America/New_York")
        disp_2 = convert_utc_for_display(second_one_thirty, "America/New_York")
        self.assertEqual((disp_1.hour, disp_1.minute), (1, 30))
        self.assertEqual((disp_2.hour, disp_2.minute), (1, 30))
        self.assertEqual(disp_1.utcoffset(), dt.timedelta(hours=-4))
        self.assertEqual(disp_2.utcoffset(), dt.timedelta(hours=-5))
        # Ordering in UTC remains exact despite identical wall-clock strings
        self.assertEqual(compare_utc_timestamps(first_one_thirty, second_one_thirty), -1)

        # 3. Streak calculation across US spring-forward DST boundary without false reset
        streak = calculate_streak_with_grace(
            [
                "2026-03-08T04:30:00Z",  # Mar 7 23:30 EST in NY
                "2026-03-09T03:30:00Z",  # Mar 8 23:30 EDT in NY (23h day)
                "2026-03-10T03:30:00Z",  # Mar 9 23:30 EDT in NY
            ],
            current_date_iso="2026-03-10T03:45:00Z",
            grace_days_allowed=0,
            timezone_name="America/New_York",
        )
        self.assertEqual(streak["current_streak"], 3)

        # 4. Deadline filtering across midnight UTC boundary
        upcoming = get_upcoming_deadline_reminders(
            [
                {"id": "1", "company": "Acme", "deadline": "2026-11-16T00:01:00Z"},
                {"id": "2", "company": "Late", "deadline": "2026-11-15T23:59:00"},
                {"id": "3", "company": "Far", "deadline": "2026-11-30"},
            ],
            within_days=3,
            today=dt.date(2026, 11, 16),
        )
        self.assertEqual([item["id"] for item in upcoming], ["1"])


if __name__ == "__main__":
    unittest.main()
