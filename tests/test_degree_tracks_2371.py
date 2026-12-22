"""
Tests for BCA / MCA / B.Sc Degree Tracks & Default Context (#2371).
"""

from pathlib import Path
import tempfile
import unittest

from utils.degree_tracks_service import (
    apply_degree_context_to_roadmap_inputs,
    clear_student_degree_track,
    compute_degree_skill_gap,
    get_degree_track,
    get_student_degree_id,
    load_degree_tracks_catalog,
    resolve_degree_context,
    set_student_degree_track,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app

    _HAS_FLASK_APP = True
except Exception as exc:
    _HAS_FLASK_APP = False
    _FLASK_ERR = str(exc)


class TestDegreeTracksDataAndLogic(unittest.TestCase):
    def test_catalog_has_bca_mca_bsc_with_roles_eligibility_skills_and_resume_note(self):
        catalog = load_degree_tracks_catalog()
        self.assertTrue(catalog["last_reviewed"])
        by_id = {t["id"]: t for t in catalog["tracks"]}

        for required_id in ("bca", "mca", "bsc_cs_it"):
            self.assertIn(required_id, by_id)
            track = by_id[required_id]
            self.assertTrue(track["is_non_engineering"])
            self.assertGreaterEqual(len(track["common_roles"]), 3)
            self.assertGreaterEqual(len(track["priority_skills"]), 4)
            self.assertTrue(track["recommended_role_id"])
            self.assertTrue(track["typical_eligibility"]["campus_parity_note"].strip())
            self.assertTrue(track["resume_presentation_note"].strip())

    def test_student_selection_persists_and_supplies_roadmap_and_skill_gap_context(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = f"{tmpdir}/degree_tracks.db"

            # Unselected initially
            self.assertIsNone(get_student_degree_id("alice", db_path=db_path))
            self.assertIsNone(resolve_degree_context("alice", db_path=db_path))

            # Select BCA
            saved = set_student_degree_track("alice", "bca", db_path=db_path)
            self.assertIsNotNone(saved)
            self.assertEqual(saved["id"], "bca")
            self.assertEqual(get_student_degree_id("alice", db_path=db_path), "bca")

            resolved = resolve_degree_context("alice", db_path=db_path)
            self.assertEqual(resolved["id"], "bca")
            self.assertEqual(resolved["recommended_role_id"], "web_developer")

            # Roadmap defaults merge BCA priority skills not already owned
            merged, eff_role = apply_degree_context_to_roadmap_inputs(
                ["Docker"],
                resolved,
                target_role="Target Role",
                candidate_skills=["SQL"],
            )
            skill_names = {
                (item["skill"] if isinstance(item, dict) else item).lower() for item in merged
            }
            self.assertIn("docker", skill_names)
            self.assertIn("javascript", skill_names)
            # SQL already owned by student should not be re-added as missing
            self.assertNotIn("sql", skill_names)
            self.assertIn("BCA", eff_role)

            # Skill gap computes track priority coverage
            gap = compute_degree_skill_gap(["JavaScript", "SQL"], resolved)
            self.assertEqual(gap["degree_id"], "bca")
            self.assertEqual(gap["matched_skills"], ["JavaScript", "SQL"])
            self.assertGreater(len(gap["missing_priorities"]), 0)
            self.assertGreater(gap["readiness_pct"], 0)

            # Clearing restores standard unselected state
            clear_student_degree_track("alice", db_path=db_path)
            self.assertIsNone(get_student_degree_id("alice", db_path=db_path))

            with self.assertRaises(ValueError):
                set_student_degree_track("alice", "unknown_degree", db_path=db_path)

    def test_existing_flows_unchanged_without_degree_selection(self):
        original_gaps = ["System Design", "Redis"]
        merged, role = apply_degree_context_to_roadmap_inputs(
            original_gaps,
            None,
            target_role="Software Developer",
            candidate_skills=["Python"],
        )
        self.assertEqual(merged, original_gaps)
        self.assertEqual(role, "Software Developer")


class TestDegreeTracksIntegrationAndTemplates(unittest.TestCase):
    def test_wiring_across_blueprints_profile_dashboard_and_nav(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("from blueprints.degree_tracks import degree_tracks_bp", routes_init)
        self.assertIn("app.register_blueprint(degree_tracks_bp)", routes_init)

        auth_py = (REPO_ROOT / "routes" / "auth.py").read_text(encoding="utf-8")
        self.assertIn("selected_degree_track", auth_py)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("resolve_degree_context", analysis_py)
        self.assertIn("selected_degree_track", analysis_py)

        profile_html = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        self.assertIn("profileDegreeTrack", profile_html)
        self.assertIn("Resume Presentation Note", profile_html)

        dash_html = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("dashboardDegreeTrackBanner", dash_html)

        deg_html = (REPO_ROOT / "templates" / "degree_tracks.html").read_text(encoding="utf-8")
        self.assertIn("Presenting a Non-Engineering Degree on Your Resume", deg_html)
        self.assertIn("degreeLastReviewed", deg_html)

        idx_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/degree-tracks"', idx_html)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 not installed")
    def test_templates_parse_cleanly_in_jinja2(self):
        env = Environment()
        for rel in (
            "templates/degree_tracks.html",
            "templates/profile.html",
            "templates/dashboard.html",
        ):
            env.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))

    @unittest.skipUnless(
        _HAS_FLASK_APP,
        f"Flask runtime unavailable locally: {_FLASK_ERR if not _HAS_FLASK_APP else ''}",
    )
    def test_degree_tracks_routes(self):
        app.config["TESTING"] = True
        with app.test_client() as client:
            page = client.get("/degree-tracks?degree=mca")
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"MCA (Master of Computer Applications)", page.data)

            sel = client.post("/api/degree-tracks/select", json={"degree_id": "bsc_cs_it"})
            self.assertEqual(sel.status_code, 200)
            self.assertEqual(sel.get_json()["selected_degree_id"], "bsc_cs_it")

            clr = client.post("/api/degree-tracks/clear", json={})
            self.assertEqual(clr.status_code, 200)
            self.assertIsNone(clr.get_json()["selected_degree_id"])


if __name__ == "__main__":
    unittest.main()
