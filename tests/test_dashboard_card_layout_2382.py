"""
Tests for Issue #2382: Customizable Dashboard Card Layout.
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from utils.dashboard_layout_service import (
    DEFAULT_DASHBOARD_CARDS,
    DashboardLayoutError,
    get_dashboard_layout,
    merge_dashboard_layout,
    reset_dashboard_layout,
    save_dashboard_layout,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = (
    importlib.util.find_spec("flask") is not None
    and importlib.util.find_spec("dotenv") is not None
)


class TestDashboardCardLayout2382(unittest.TestCase):
    def test_order_persists_across_sessions_and_reset_restores_hidden_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "layout.db")

            # Initial default layout -> all visible in default order
            initial = get_dashboard_layout(student_id="stu_layout_1", db_path=db_path)
            self.assertFalse(initial["is_customized"])
            self.assertEqual(initial["hidden_ids"], [])
            self.assertEqual(
                initial["ordered_visible_ids"],
                [c["id"] for c in DEFAULT_DASHBOARD_CARDS],
            )

            # Student hides two cards and moves company_benchmark to the top
            custom_order = [
                "company_benchmark",
                "aptitude_readiness",
                "next_action",
                "readiness_summary",
                "daily_streak",
                "study_timer",
            ]
            save_dashboard_layout(
                student_id="stu_layout_1",
                order_ids=custom_order,
                hidden_ids=["daily_streak", "study_timer"],
                db_path=db_path,
            )

            # New session load from SQLite preserves exact order & hidden cards
            reloaded = get_dashboard_layout(student_id="stu_layout_1", db_path=db_path)
            self.assertTrue(reloaded["is_customized"])
            self.assertEqual(reloaded["order_ids"], custom_order)
            self.assertEqual(reloaded["hidden_ids"], ["daily_streak", "study_timer"])
            self.assertEqual(
                reloaded["ordered_visible_ids"],
                ["company_benchmark", "aptitude_readiness", "next_action", "readiness_summary"],
            )

            # Other students keep default untouched
            other = get_dashboard_layout(student_id="stu_layout_2", db_path=db_path)
            self.assertFalse(other["is_customized"])
            self.assertEqual(other["hidden_ids"], [])

            # Reset restores all cards in default order
            reset_state = reset_dashboard_layout(student_id="stu_layout_1", db_path=db_path)
            self.assertFalse(reset_state["is_customized"])
            self.assertEqual(reset_state["hidden_ids"], [])
            self.assertEqual(
                reset_state["ordered_visible_ids"],
                [c["id"] for c in DEFAULT_DASHBOARD_CARDS],
            )
            self.assertEqual(get_dashboard_layout(student_id="stu_layout_1", db_path=db_path)["hidden_ids"], [])

    def test_new_cards_appear_by_default_for_existing_saved_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "upgrade.db")
            old_catalog = list(DEFAULT_DASHBOARD_CARDS[:4])

            save_dashboard_layout(
                student_id="existing_user",
                order_ids=["readiness_summary", "study_timer", "daily_streak", "next_action"],
                hidden_ids=["study_timer"],
                catalog=old_catalog,
                db_path=db_path,
            )

            # Upgrade catalog with two brand-new dashboard cards
            expanded_catalog = old_catalog + [
                {
                    "id": "interview_readiness_new",
                    "title": "Interview Readiness New Card",
                    "description": "Newly added card",
                    "dom_id": "interviewReadinessNewCard",
                },
                {
                    "id": "roadmap_refresh_new",
                    "title": "Spaced Refresh Radar",
                    "description": "Newly added card",
                    "dom_id": "roadmapRefreshNewCard",
                },
            ]

            upgraded = get_dashboard_layout(
                student_id="existing_user",
                catalog=expanded_catalog,
                db_path=db_path,
            )
            self.assertIn("interview_readiness_new", upgraded["ordered_visible_ids"])
            self.assertIn("roadmap_refresh_new", upgraded["ordered_visible_ids"])
            # Previously hidden card stays hidden; saved front order preserved
            self.assertEqual(upgraded["hidden_ids"], ["study_timer"])
            self.assertEqual(upgraded["ordered_visible_ids"][0], "readiness_summary")

    def test_session_fallback_and_validation(self):
        sess: dict = {}
        save_dashboard_layout(
            order_ids=["aptitude_readiness", "next_action"],
            hidden_ids=["next_action"],
            session_store=sess,
        )
        loaded = get_dashboard_layout(session_store=sess)
        self.assertTrue(loaded["is_customized"])
        self.assertEqual(loaded["ordered_visible_ids"][0], "aptitude_readiness")
        self.assertEqual(loaded["hidden_ids"], ["next_action"])

        with self.assertRaises(DashboardLayoutError):
            save_dashboard_layout(order_ids="not-a-list")

        reset_res = reset_dashboard_layout(session_store=sess)
        self.assertFalse(reset_res["is_customized"])
        self.assertEqual(reset_res["hidden_ids"], [])

    def test_rendered_html_omits_hidden_cards_reorders_and_supports_keyboard_and_pointer(self):
        env = Environment(
            loader=FileSystemLoader(str(REPO_ROOT / "templates")),
            autoescape=True,
        )
        env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"
        env.globals["csrf_token"] = lambda: "test-csrf"
        # Ensure dashboard.html and base.html also parse cleanly
        for tpl_name in ("dashboard.html", "dashboard_layout.html", "base.html"):
            env.parse((REPO_ROOT / "templates" / tpl_name).read_text(encoding="utf-8"), name=tpl_name)

        layout = merge_dashboard_layout(
            ["company_benchmark", "next_action", "daily_streak", "study_timer", "readiness_summary", "aptitude_readiness"],
            ["daily_streak", "study_timer"],
        )
        tpl = env.get_template("dashboard_layout.html")
        rendered = tpl.render(
            layout=layout,
            session={},
            request=type("Req", (), {"path": "/dashboard-layout"})(),
        )

        # Hidden cards do not render in the preview card container at all
        preview_section = rendered.split('id="renderedLayoutCardsPreview"')[1]
        self.assertNotIn('id="dailyStreakCard"', preview_section)
        self.assertNotIn('id="studyTimeTrackerCard"', preview_section)

        # Reordered cards appear in exact DOM order
        idx_bench = preview_section.index('id="companyBenchmarkCard"')
        idx_next = preview_section.index('id="nextBestActionCard"')
        self.assertLess(idx_bench, idx_next)

        # Both keyboard (ArrowUp/ArrowDown + buttons) and pointer drag-and-drop exist
        self.assertIn('draggable="true"', rendered)
        self.assertIn("ArrowUp", rendered)
        self.assertIn("ArrowDown", rendered)
        self.assertIn("btn-move-up", rendered)
        self.assertIn("btn-move-down", rendered)
        self.assertIn('dash-layout-row', (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8"))

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("dashboard_layout_bp", routes_init)

    @unittest.skipUnless(_HAS_FLASK, "Flask/dotenv required for HTTP endpoint tests")
    def test_flask_dashboard_layout_endpoints(self):
        import utils.dashboard_layout_service as dl_mod
        from app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app()
            app.config["TESTING"] = True
            app.config["WTF_CSRF_ENABLED"] = False
            orig_db = dl_mod.Config.DATABASE_PATH
            dl_mod.Config.DATABASE_PATH = str(Path(tmp) / "flask_layout.db")
            try:
                client = app.test_client()
                with client.session_transaction() as sess:
                    sess["user_id"] = "layout_http_user"

                page = client.get("/dashboard-layout")
                self.assertEqual(page.status_code, 200)
                self.assertIn(b"Customize Dashboard Cards", page.data)

                save_res = client.post(
                    "/api/dashboard/layout",
                    json={"order_ids": ["company_benchmark", "next_action"], "hidden_ids": ["daily_streak"]},
                )
                self.assertEqual(save_res.status_code, 200)
                self.assertEqual(save_res.get_json()["layout"]["ordered_visible_ids"][0], "company_benchmark")

                after_page = client.get("/dashboard-layout")
                preview_html = after_page.data.split(b'id="renderedLayoutCardsPreview"')[1]
                self.assertNotIn(b'id="dailyStreakCard"', preview_html)

                reset_res = client.post("/api/dashboard/layout/reset", json={})
                self.assertEqual(reset_res.status_code, 200)
                self.assertEqual(reset_res.get_json()["layout"]["hidden_ids"], [])
            finally:
                dl_mod.Config.DATABASE_PATH = orig_db


if __name__ == "__main__":
    unittest.main()
