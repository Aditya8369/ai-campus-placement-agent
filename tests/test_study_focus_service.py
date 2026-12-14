"""
Unit tests for Daily Study Focus Timer & Goals:
- Up to 3 daily goals enforced and ticks persist in session
- Weekly summary computes completed goals and focus minutes
- JSON export and restore brings back goals and totals (rejects invalid JSON)
- Background-accurate Date.now() + visibilitychange timer and routes exist
"""

from datetime import date
import os
import unittest

from utils.study_focus_service import (
    add_daily_goal,
    export_study_focus_json,
    get_study_focus_state,
    import_study_focus_json,
    record_focus_session,
    toggle_daily_goal,
    update_timer_config,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestStudyFocusService(unittest.TestCase):
    def test_daily_goals_limit_three_and_persist_in_session(self):
        sess = {}
        today = date(2026, 9, 10)
        for i in range(1, 4):
            ok, err, state = add_daily_goal(sess, f"Goal {i}", today=today)
            self.assertTrue(ok, err)
            self.assertEqual(len(state["today_goals"]), i)

        # 4th goal on same day rejected
        ok4, err4, state4 = add_daily_goal(sess, "Goal 4", today=today)
        self.assertFalse(ok4)
        self.assertIn("3 goals", err4)
        self.assertEqual(len(state4["today_goals"]), 3)

        # Tick persists in session
        first_id = state4["today_goals"][0]["id"]
        toggled = toggle_daily_goal(sess, first_id, True, today=today)
        self.assertTrue(toggled["today_goals"][0]["completed"])
        reloaded = get_study_focus_state(sess, today=today)
        self.assertTrue(reloaded["today_goals"][0]["completed"])

    def test_weekly_summary_and_export_restore_round_trip(self):
        sess = {}
        today = date(2026, 9, 10)
        update_timer_config(sess, work_minutes=40, break_minutes=10, today=today)
        _, _, st = add_daily_goal(sess, "Solve 3 DP problems", today=today)
        gid = st["today_goals"][0]["id"]
        toggle_daily_goal(sess, gid, True, today=today)
        record_focus_session(sess, 40, day_str="2026-09-10", today=today)
        record_focus_session(sess, 25, day_str="2026-09-08", today=today)

        state = get_study_focus_state(sess, today=today)
        self.assertEqual(state["weekly_summary"]["completed_goals"], 1)
        self.assertEqual(state["weekly_summary"]["focus_minutes"], 65)

        exported = export_study_focus_json(sess)

        # Restore into a fresh session
        fresh_sess = {}
        ok, _, restored = import_study_focus_json(exported, fresh_sess, today=today)
        self.assertTrue(ok)
        self.assertEqual(restored["work_minutes"], 40)
        self.assertEqual(restored["break_minutes"], 10)
        self.assertEqual(restored["weekly_summary"]["completed_goals"], 1)
        self.assertEqual(restored["weekly_summary"]["focus_minutes"], 65)
        self.assertEqual(restored["today_goals"][0]["text"], "Solve 3 DP problems")
        self.assertTrue(restored["today_goals"][0]["completed"])

        # Invalid JSON rejected without losing existing session data
        bad_ok, _, after_bad = import_study_focus_json("{bad json", fresh_sess, today=today)
        self.assertFalse(bad_ok)
        self.assertEqual(after_bad["weekly_summary"]["focus_minutes"], 65)

    def test_routes_and_background_accurate_timer_ui_exist(self):
        with open(os.path.join(REPO_ROOT, "routes", "tracker.py"), "r", encoding="utf-8") as f:
            tracker_src = f.read()
        for route in (
            "/study-focus",
            "/api/study-focus/config",
            "/api/study-focus/goal",
            "/api/study-focus/export",
            "/api/study-focus/import",
        ):
            self.assertIn(route, tracker_src)

        with open(os.path.join(REPO_ROOT, "templates", "study_focus.html"), "r", encoding="utf-8") as f:
            tmpl = f.read()
        for token in (
            "Date.now()",
            "visibilitychange",
            "focusPhaseBadge",
            "weeklyCompletedGoals",
            "weeklyFocusMinutes",
            "importStudyFocusFile",
        ):
            self.assertIn(token, tmpl)


if __name__ == "__main__":
    unittest.main()
