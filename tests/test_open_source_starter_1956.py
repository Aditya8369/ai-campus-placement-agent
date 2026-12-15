import os
import pathlib
import re
import tempfile
import unittest

from utils.open_source_starter import (
    DEFAULT_DATA_PATH,
    OpenSourceStarterError,
    get_student_starter_state,
    load_open_source_guide,
    toggle_checklist_item,
)


REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class OpenSourceStarterIssue1956Tests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_oss_1956.db")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_data_file_has_steps_templates_programs_and_last_reviewed_date(self):
        guide = load_open_source_guide(DEFAULT_DATA_PATH)
        self.assertRegex(guide.get("last_reviewed", ""), r"^\d{4}-\d{2}-\d{2}$")

        step_titles = [s["title"] for s in guide.get("steps", [])]
        self.assertEqual(
            step_titles,
            ["Pick a Project", "Read the Guide", "Find a Beginner Issue", "Make a PR"],
        )
        for step in guide["steps"]:
            self.assertGreaterEqual(len(step.get("checklist", [])), 2)

        self.assertGreaterEqual(len(guide.get("resume_templates", [])), 2)
        for tmpl in guide["resume_templates"]:
            self.assertTrue(tmpl.get("title"))
            self.assertTrue(tmpl.get("template"))

        self.assertGreaterEqual(len(guide.get("programs", [])), 4)
        for prog in guide["programs"]:
            self.assertTrue(prog.get("name"))
            self.assertTrue(str(prog.get("url", "")).startswith("https://"))

    def test_per_student_checklist_saved_and_isolated(self):
        stu_a = "student-oss-a"
        stu_b = "student-oss-b"

        init_a = get_student_starter_state(stu_a, db_path=self.db_path)
        self.assertEqual(init_a["completed_count"], 0)
        self.assertGreaterEqual(init_a["total_count"], 8)

        after_tick = toggle_checklist_item(stu_a, "oss-pick-1", completed=True, db_path=self.db_path)
        after_tick = toggle_checklist_item(stu_a, "oss-pr-2", completed=True, db_path=self.db_path)
        self.assertEqual(after_tick["completed_count"], 2)

        # Student B remains untouched
        state_b = get_student_starter_state(stu_b, db_path=self.db_path)
        self.assertEqual(state_b["completed_count"], 0)

        # Re-loading Student A restores persisted ticks
        reloaded_a = get_student_starter_state(stu_a, db_path=self.db_path)
        checked_ids = {
            item["id"]
            for step in reloaded_a["steps"]
            for item in step["checklist"]
            if item["completed"]
        }
        self.assertEqual(checked_ids, {"oss-pick-1", "oss-pr-2"})

        # Unticking works
        after_untick = toggle_checklist_item(stu_a, "oss-pick-1", completed=False, db_path=self.db_path)
        self.assertEqual(after_untick["completed_count"], 1)

        # Invalid item or missing student ID rejected cleanly
        with self.assertRaises(OpenSourceStarterError) as ctx_item:
            toggle_checklist_item(stu_a, "nonexistent-step", completed=True, db_path=self.db_path)
        self.assertEqual(ctx_item.exception.status_code, 400)

        with self.assertRaises(OpenSourceStarterError) as ctx_user:
            toggle_checklist_item("", "oss-pick-1", completed=True, db_path=self.db_path)
        self.assertEqual(ctx_user.exception.status_code, 401)

    def test_template_js_and_blueprint_wiring(self):
        html = (REPO_ROOT / "templates" / "open_source_starter.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "open_source_starter.js").read_text(encoding="utf-8")
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")

        self.assertIn("oss-checklist-checkbox", html)
        self.assertIn("btn-copy-oss-template", html)
        self.assertIn("guide.last_reviewed", html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)

        self.assertIn("/api/open-source-starter/checklist", js)
        self.assertIn("clipboard.writeText", js)
        self.assertIn("open_source_starter_bp", routes_init)


if __name__ == "__main__":
    unittest.main()
