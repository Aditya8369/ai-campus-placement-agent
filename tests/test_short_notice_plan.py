from datetime import date, timedelta
from pathlib import Path
import unittest

from utils.short_notice_plan_service import (
    generate_short_notice_plan,
    restore_plan_progress,
    serialize_plan_progress,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class ShortNoticePlanTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 4)

    def test_plan_length_matches_days_remaining_and_adapts_modes(self):
        for offset, expected_mode in [(2, "sprint"), (6, "standard"), (18, "extended")]:
            target_date = (self.today + timedelta(days=offset)).isoformat()
            plan = generate_short_notice_plan(
                interview_date=target_date,
                company="Google",
                role="Backend Engineer",
                hours_per_day=4.0,
                today=self.today,
            )
            self.assertTrue(plan["success"])
            self.assertEqual(plan["days_remaining"], offset)
            self.assertEqual(plan["plan_length"], offset)
            self.assertEqual(len(plan["days"]), offset)
            self.assertEqual(plan["mode"], expected_mode)
            self.assertTrue(plan["days"][-1]["is_light_day"])

            categories = {
                task["category"]
                for day in plan["days"]
                for task in day["tasks"]
            }
            self.assertTrue(
                {
                    "resume_review",
                    "project_revision",
                    "core_topics",
                    "hr_questions",
                    "mock_session",
                    "final_day",
                }.issubset(categories)
            )

    def test_past_date_shows_helpful_message(self):
        past_date = (self.today - timedelta(days=2)).isoformat()
        res = generate_short_notice_plan(
            interview_date=past_date,
            company="Amazon",
            role="SDE-1",
            hours_per_day=3.0,
            today=self.today,
        )
        self.assertFalse(res["success"])
        self.assertTrue(res["is_past_date"])
        self.assertIn("past", res["error"].lower())

    def test_save_and_restore_json_brings_back_ticks(self):
        target_date = (self.today + timedelta(days=4)).isoformat()
        plan = generate_short_notice_plan(
            interview_date=target_date,
            company="Microsoft",
            role="Software Engineer",
            hours_per_day=3.5,
            today=self.today,
        )
        first_task_id = plan["days"][0]["tasks"][0]["id"]
        third_day_task_id = plan["days"][2]["tasks"][0]["id"]
        ticked_ids = [first_task_id, third_day_task_id]

        saved_json = serialize_plan_progress(plan, completed_ids=ticked_ids)
        restored = restore_plan_progress(saved_json)

        self.assertTrue(restored["success"])
        self.assertEqual(restored["completed_count"], 2)

        restored_map = {
            task["id"]: task["completed"]
            for day in restored["plan"]["days"]
            for task in day["tasks"]
        }
        self.assertTrue(restored_map[first_task_id])
        self.assertTrue(restored_map[third_day_task_id])
        self.assertFalse(restored_map[plan["days"][1]["tasks"][0]["id"]])

    def test_restore_invalid_json_returns_helpful_error(self):
        res = restore_plan_progress("{invalid json")
        self.assertFalse(res["success"])
        self.assertIn("invalid json", res["error"].lower())

    def test_routes_and_template_have_inputs_and_json_controls(self):
        template = (REPO_ROOT / "templates" / "interview_plan.html").read_text(encoding="utf-8")
        for element_id in [
            'id="interviewDateInput"',
            'id="interviewCompanyInput"',
            'id="interviewRoleInput"',
            'id="hoursPerDayInput"',
            'id="btnSavePlanJson"',
            'id="restorePlanFileInput"',
        ]:
            self.assertIn(element_id, template)

        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        self.assertIn("/interview-plan", interview_py)
        self.assertIn("/api/interview-plan/generate", interview_py)
        self.assertIn("/api/interview-plan/restore", interview_py)


if __name__ == "__main__":
    unittest.main()
