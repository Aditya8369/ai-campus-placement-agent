"""
Tests for Core Engineering Branch Tracks (#1953):
- At least 4 curated core branch tracks with skills, role profiles, sample interview
  questions, and common core-company recruitment steps
- Data lives in an extensible JSON file (`data/core_branch_tracks.json`)
- Students can select a branch track for skill gaps and preparation roadmap
- Existing software-role templates and flows remain unchanged
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestCoreBranchTracksDatasetAndExtensibility(unittest.TestCase):
    def test_at_least_four_branch_tracks_have_skills_roles_steps_and_questions(self) -> None:
        from utils.core_branch_tracks import (
            DATA_FILE_PATH,
            load_core_branch_tracks,
            validate_core_branch_tracks_schema,
        )

        self.assertTrue(DATA_FILE_PATH.exists())
        catalog = load_core_branch_tracks()
        is_valid, errs = validate_core_branch_tracks_schema(catalog)
        self.assertTrue(is_valid, errs)

        tracks = catalog["tracks"]
        self.assertGreaterEqual(len(tracks), 4)
        track_ids = {t["id"] for t in tracks}
        self.assertTrue({"mech", "eee", "ece", "civil"}.issubset(track_ids))

        for track in tracks:
            self.assertTrue(track.get("branch_code"))
            self.assertGreaterEqual(len(track["core_skills"]), 4)
            self.assertGreaterEqual(len(track["good_to_have_skills"]), 3)
            self.assertGreaterEqual(len(track["typical_tools"]), 3)
            self.assertGreaterEqual(len(track["role_profiles"]), 2)
            self.assertGreaterEqual(len(track["recruitment_steps"]), 3)
            self.assertGreaterEqual(len(track["sample_interview_questions"]), 3)

    def test_contributors_can_extend_data_file_and_invalid_entries_fail_schema(self) -> None:
        from utils.core_branch_tracks import (
            DATA_FILE_PATH,
            get_branch_track_by_id,
            list_branch_tracks,
            validate_core_branch_tracks_schema,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            ext_path = Path(tmpdir) / "extended_tracks.json"
            base = json.loads(DATA_FILE_PATH.read_text(encoding="utf-8"))
            base["tracks"].append({
                "id": "aero",
                "branch_code": "AERO",
                "name": "Aerospace Engineering",
                "short_label": "Aerospace (AERO)",
                "overview": "Covers aerodynamics, propulsion, flight mechanics, and avionics structures.",
                "core_skills": ["Aerodynamics", "Propulsion", "Flight Mechanics", "CAD"],
                "good_to_have_skills": ["CFD", "MATLAB"],
                "typical_tools": ["ANSYS Fluent", "CATIA", "MATLAB"],
                "role_profiles": [{"title": "Aerodynamics Engineer", "focus": "CFD & wind tunnel analysis", "typical_employers": ["HAL"]}],
                "recruitment_steps": [{"step": "Step 1: Technical Test", "details": "Aerodynamics & structures."}],
                "sample_interview_questions": [{"category": "Aerodynamics", "question": "Explain boundary layer separation.", "hint": "Adverse pressure gradient."}],
            })
            ext_path.write_text(json.dumps(base), encoding="utf-8")

            loaded = list_branch_tracks(data_path=ext_path)
            self.assertGreaterEqual(len(loaded), 6)
            aero = get_branch_track_by_id("AERO", data_path=ext_path)
            self.assertIsNotNone(aero)
            self.assertEqual(aero["id"], "aero")

        # Duplicate / missing required fields fail schema validation
        bad_payload = {
            "last_reviewed": "2026-12-15",
            "tracks": [{"id": "mech", "name": "Mechanical"}],
        }
        valid_bad, errors = validate_core_branch_tracks_schema(bad_payload)
        self.assertFalse(valid_bad)
        self.assertTrue(len(errors) > 0)


class TestBranchTrackSkillGapAndRoadmapFlows(unittest.TestCase):
    def test_branch_skill_gap_and_roadmap_for_core_students(self) -> None:
        from utils.core_branch_tracks import (
            CoreBranchTrackError,
            build_branch_track_roadmap,
            evaluate_branch_track_skill_gap,
            format_branch_track_as_job_description,
            get_branch_track_by_id,
        )

        # Evaluate Mechanical Engineering student
        plan = build_branch_track_roadmap(
            candidate_skills=["Thermodynamics", "AutoCAD", "SolidWorks", "MATLAB"],
            track_id="MECH",
            weeks=4,
            hours_per_week=12,
        )
        self.assertEqual(plan["track_id"], "mech")
        self.assertEqual(plan["branch_code"], "MECH")

        gap = plan["skill_gap_analysis"]
        self.assertIn("Thermodynamics", gap["matched_skills"])
        self.assertIn("AutoCAD", gap["matched_skills"])
        self.assertIn("Fluid Mechanics", gap["missing_skills"])
        self.assertGreater(gap["match_percentage"], 0)
        self.assertLess(gap["match_percentage"], 100)
        self.assertGreaterEqual(len(plan["recruitment_steps"]), 4)
        self.assertGreaterEqual(len(plan["sample_interview_questions"]), 4)

        roadmap = plan["roadmap"]
        self.assertEqual(roadmap["weeks"], 4)
        self.assertEqual(len(roadmap["plan"]), 4)

        # JD formatter creates rich target description for pipeline compatibility
        mech_track = get_branch_track_by_id("mech")
        jd_text = format_branch_track_as_job_description(mech_track)
        self.assertIn("Mechanical Engineering", jd_text)
        self.assertIn("Recruitment Steps", jd_text)

        # Unknown track returns 404 domain error
        with self.assertRaises(CoreBranchTrackError) as ctx:
            evaluate_branch_track_skill_gap(["Python"], "nonexistent-branch")
        self.assertEqual(ctx.exception.status_code, 404)

    def test_existing_software_role_templates_remain_unchanged(self) -> None:
        role_templates_path = REPO_ROOT / "data" / "role_templates.json"
        role_templates = json.loads(role_templates_path.read_text(encoding="utf-8"))
        role_ids = {r["id"] for r in role_templates}
        self.assertTrue(
            {"software_developer", "backend_developer", "frontend_developer", "data_analyst"}.issubset(role_ids)
        )


class TestCoreBranchTracksUIAndRouteWiring(unittest.TestCase):
    def test_templates_blueprint_and_routes_wired_cleanly(self) -> None:
        tpl_html = (REPO_ROOT / "templates" / "core_branch_tracks.html").read_text(encoding="utf-8")
        js_src = (REPO_ROOT / "static" / "js" / "core_branch_tracks.js").read_text(encoding="utf-8")
        bp_src = (REPO_ROOT / "blueprints" / "core_branch_tracks.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        analysis_src = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        self.assertIn("Common Core-Company Recruitment Steps", tpl_html)
        self.assertIn("Sample Core Interview Questions", tpl_html)
        self.assertIn("Core Role Profiles", tpl_html)
        self.assertIn("btnGenerateBranchPlan", tpl_html)
        self.assertIn("/api/core-branch-tracks/roadmap", js_src)

        self.assertIn("/core-branch-tracks", bp_src)
        self.assertIn("/api/core-branch-tracks", bp_src)
        self.assertIn("/api/core-branch-tracks/skill-gap", bp_src)
        self.assertIn("/api/core-branch-tracks/roadmap", bp_src)

        self.assertIn("core_branch_tracks_bp", init_src)
        self.assertIn("format_branch_track_as_job_description", analysis_src)
        # Software role template selection stays intact
        self.assertIn('id="roleTemplateSelect"', index_html)
        self.assertIn('id="branchTrackSelect"', index_html)
        self.assertIn("/core-branch-tracks", index_html)


if __name__ == "__main__":
    unittest.main()
