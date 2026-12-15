"""Tests for Issue #1946: higher-studies (MS/MBA/GATE) vs placement path comparison."""

import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

try:
    import dotenv  # noqa: F401
except ImportError:
    import sys
    import types

    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.higher_studies_service import (
    DEFAULT_DATA_PATH,
    HigherStudiesDataError,
    compare_selected_paths,
    evaluate_goal_questionnaire,
    link_checklist_to_study_planner,
    load_higher_studies_data,
)
from utils.study_planner_engine import generate_weekly_study_plan, get_weekly_study_timetable


REPO_ROOT = Path(__file__).resolve().parents[1]


class TestHigherStudiesPaths(unittest.TestCase):
    def test_curated_data_file_has_last_reviewed_and_all_paths(self):
        data = load_higher_studies_data(DEFAULT_DATA_PATH)
        self.assertIn("last_reviewed", data)
        date.fromisoformat(data["last_reviewed"])

        ids = [p["id"] for p in data["paths"]]
        self.assertEqual(ids, ["placement", "gate", "ms", "mba"])
        for p in data["paths"]:
            self.assertTrue(p["timeline"], f"{p['id']} timeline empty")
            self.assertTrue(p["checklist"], f"{p['id']} checklist empty")

    def test_rejects_missing_or_invalid_last_reviewed_date(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_file = Path(tmpdir) / "bad.json"
            bad_file.write_text(json.dumps({"last_reviewed": "invalid-date", "paths": []}), encoding="utf-8")
            with self.assertRaises(HigherStudiesDataError):
                load_higher_studies_data(bad_file)

    def test_questionnaire_compares_placement_and_higher_studies_goals(self):
        gate_rec = evaluate_goal_questionnaire(
            {
                "primary_horizon": "technical_depth",
                "prep_style": "core_engineering_theory",
                "financial_preference": "low_cost_stipend",
                "parallel_backup": "single_focus",
            }
        )
        self.assertEqual(gate_rec["recommended_paths"][0], "gate")

        ms_parallel = evaluate_goal_questionnaire(
            {
                "primary_horizon": "global_degree",
                "prep_style": "profile_sop_essays",
                "financial_preference": "education_loan_roi",
                "parallel_backup": "parallel_yes",
            }
        )
        self.assertEqual(ms_parallel["recommended_paths"], ["ms", "placement"])

        mba_rec = evaluate_goal_questionnaire(
            {
                "primary_horizon": "business_leadership",
                "prep_style": "quant_verbal_cases",
                "financial_preference": "education_loan_roi",
                "parallel_backup": "single_focus",
            }
        )
        self.assertEqual(mba_rec["recommended_paths"][0], "mba")

    def test_pick_one_or_multiple_paths_returns_overviews_and_checklists(self):
        single = compare_selected_paths(["ms"])
        self.assertEqual(single["selected_count"], 1)
        self.assertEqual(single["selected_ids"], ["ms"])
        self.assertEqual(single["selected_paths"][0]["id"], "ms")
        self.assertTrue(single["planner_ready_items"])

        multi = compare_selected_paths(["placement", "gate", "mba", "unknown_track"])
        self.assertEqual(multi["selected_count"], 3)
        self.assertEqual(multi["selected_ids"], ["placement", "gate", "mba"])
        self.assertEqual(len(multi["comparison_rows"]), 5)
        for row in multi["comparison_rows"]:
            self.assertEqual(set(row["values"].keys()), {"placement", "gate", "mba"})

    def test_link_checklist_items_into_study_planner_preserves_existing_placement_blocks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "planner_test.db")
            user_id = "student_hs_1"

            # Existing placement study planner remains completely intact
            baseline = generate_weekly_study_plan(
                user_id=user_id,
                payload={"weekday_hours_per_day": 1.0, "weekend_hours_per_day": 2.0, "block_minutes": 60},
                db_path=db_path,
            )
            initial_count = baseline["summary"]["total_blocks"]
            self.assertGreater(initial_count, 0)

            res = link_checklist_to_study_planner(
                user_id=user_id,
                selected_ids=["gate", "mba"],
                db_path=db_path,
            )
            self.assertGreater(res["added_count"], 0)
            after = get_weekly_study_timetable(user_id=user_id, db_path=db_path)
            self.assertEqual(after["summary"]["total_blocks"], initial_count + res["added_count"])

            # Repeating link skips duplicates instead of duplicating blocks
            repeat = link_checklist_to_study_planner(
                user_id=user_id,
                selected_ids=["gate", "mba"],
                db_path=db_path,
            )
            self.assertEqual(repeat["added_count"], 0)
            self.assertEqual(repeat["skipped_count"], res["added_count"])

    def test_blueprint_routes_template_and_navigation_wiring(self):
        bp_src = (REPO_ROOT / "blueprints" / "higher_studies.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        tpl_src = (REPO_ROOT / "templates" / "higher_studies.html").read_text(encoding="utf-8")
        base_src = (REPO_ROOT / "templates" / "base.html").read_text(encoding="utf-8")

        self.assertIn('"/higher-studies"', bp_src)
        self.assertIn('"/api/higher-studies/paths"', bp_src)
        self.assertIn('"/api/higher-studies/questionnaire"', bp_src)
        self.assertIn('"/api/higher-studies/link-planner"', bp_src)
        self.assertIn("higher_studies_bp", init_src)
        self.assertIn("dataset.last_reviewed", tpl_src)
        self.assertIn("btnAddSelectedToStudyPlanner", tpl_src)
        self.assertIn('href="/higher-studies"', base_src)


if __name__ == "__main__":
    unittest.main()
