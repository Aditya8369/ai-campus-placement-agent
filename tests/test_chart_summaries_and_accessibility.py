"""Tests for chart data tables, dynamic aria-describedby summaries, and keyboard accessibility (#1132)."""

import importlib.util
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

HAS_JINJA_AND_BS4 = (
    importlib.util.find_spec("jinja2") is not None
    and importlib.util.find_spec("bs4") is not None
)


class TestAllChartsAccessibilityContracts(unittest.TestCase):
    """Verifies every data chart across templates has a table, summary link, and keyboard hooks."""

    EXPECTED_CHARTS = [
        ("dashboard.html", "weeklyStudyBarChart", "weeklyStudyChartSummary", "weeklyStudyTable"),
        ("dashboard.html", "skillCategoryRadarChart", "skillRadarSummary", "skillRadarTable"),
        ("dashboard.html", "progressTrendChart", "progressTrendSummary", "progressTrendTable"),
        ("dashboard.html", "skillsComparisonChart", "skillsComparisonSummary", "skillsComparisonTable"),
        ("compare_previous.html", "atsTrendCanvas", "atsTrendSummary", "atsTrendTable"),
        ("interview_history.html", "scoreTrendChart", "scoreTrendSummary", "scoreTrendTable"),
        ("batch_compare.html", "companyRadarCanvas", "companyRadarSummary", "radarDimensionsTable"),
        ("admin_ai_metrics.html", "dailyMetricsChart", "dailyMetricsSummary", "dailyMetricsTable"),
        ("admin_feature_usage.html", "featureUsageChart", "featureUsageSummary", "featureUsageDailyTable"),
    ]

    def test_every_chart_has_summary_aria_describedby_focus_and_table(self):
        for rel_tmpl, canvas_id, summary_id, table_id in self.EXPECTED_CHARTS:
            html = (REPO_ROOT / "templates" / rel_tmpl).read_text(encoding="utf-8")
            canvas_match = re.search(
                rf'<canvas[^>]+id="{canvas_id}"[^>]*>',
                html,
                re.DOTALL,
            )
            self.assertIsNotNone(canvas_match, f"Missing canvas #{canvas_id} in {rel_tmpl}")
            canvas_tag = canvas_match.group(0)
            self.assertIn('role="img"', canvas_tag, f"#{canvas_id} missing role='img'")
            self.assertIn('tabindex="0"', canvas_tag, f"#{canvas_id} missing keyboard tabindex='0'")
            self.assertIn(
                f'aria-describedby="{summary_id}"',
                canvas_tag,
                f"#{canvas_id} missing aria-describedby='{summary_id}'",
            )
            self.assertIn(f'id="{summary_id}"', html, f"Missing summary #{summary_id} in {rel_tmpl}")
            self.assertIn(f'id="{table_id}"', html, f"Missing alternative table #{table_id} in {rel_tmpl}")

    def test_admin_feature_usage_loads_chart_accessibility_bundle(self):
        html = (REPO_ROOT / "templates" / "admin_feature_usage.html").read_text(encoding="utf-8")
        self.assertIn("js/modules/common.js", html)

    def test_chart_accessibility_js_and_css_provide_keyboard_navigation(self):
        js = (REPO_ROOT / "static" / "js" / "modules" / "chart_accessibility.js").read_text(encoding="utf-8")
        css = (REPO_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")

        self.assertIn("enableKeyboardChartNavigation", js)
        self.assertIn("buildSeriesSummaryText", js)
        for key_name in ("ArrowRight", "ArrowLeft", "Home", "End"):
            self.assertIn(key_name, js)
        self.assertIn('canvas[role="img"]:focus-visible', css)

        if shutil.which("node"):
            node_check = (
                f"import {{ buildSeriesSummaryText }} from '{(REPO_ROOT / 'static' / 'js' / 'modules' / 'chart_accessibility.js').as_posix()}';"
                "const up = buildSeriesSummaryText('ATS score', [58, 63, 68, 71], '', 'analyses');"
                "if (up !== 'ATS score rose from 58 to 71 over 4 analyses.') { throw new Error(up); }"
                "const down = buildSeriesSummaryText('ATS score', [80, 72], '', 'analyses');"
                "if (down !== 'ATS score changed from 80 to 72 over 2 analyses.') { throw new Error(down); }"
            )
            proc = subprocess.run(
                ["node", "--input-type=module", "-e", node_check],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)


@unittest.skipUnless(HAS_JINJA_AND_BS4, "jinja2 and beautifulsoup4 required for rendered HTML audit")
class TestRenderedChartSummariesAndTables(unittest.TestCase):
    """Renders templates with changing datasets and verifies summary updates & Axe-style HTML checks."""

    def setUp(self):
        from jinja2 import Environment, FileSystemLoader
        from utils.formatters import format_date_ist, format_datetime_ist

        self.env = Environment(loader=FileSystemLoader(str(REPO_ROOT / "templates")))
        self.env.filters["format_datetime_ist"] = format_datetime_ist
        self.env.filters["format_date_ist"] = format_date_ist
        self.env.filters["format_time_ist"] = lambda v: str(v or "")
        self.env.filters["safe_notes"] = lambda v: str(v or "")
        self.env.filters["safe_text"] = lambda v: str(v or "")
        self.env.filters["sanitize_html"] = lambda v: str(v or "")
        self.env.filters["safe_url"] = lambda v: str(v or "")
        self.env.filters["is_safe_url"] = lambda v: True
        self.env.filters["safe_break"] = lambda v: str(v or "")
        self.env.globals["url_for"] = lambda endpoint, **kw: f"/static/{kw.get('filename', '')}" if endpoint == "static" else "/"
        self.env.globals["csrf_token"] = lambda: "tok"
        self.env.globals["session"] = {}
        self.env.globals["get_flashed_messages"] = lambda **kw: []
        self.env.globals["request"] = type("Req", (), {"args": {}, "path": "/dashboard"})()

    def test_dashboard_chart_summaries_and_weekly_table_update_with_data(self):
        from bs4 import BeautifulSoup
        from jinja2 import ChainableUndefined, Environment, FileSystemLoader
        from utils.accessibility_audit import audit_html_accessibility

        dash_env = Environment(
            loader=FileSystemLoader(str(REPO_ROOT / "templates")),
            undefined=ChainableUndefined,
        )
        dash_env.filters.update(self.env.filters)
        dash_env.globals.update(self.env.globals)
        tpl = dash_env.get_template("dashboard.html")
        common_kwargs = {
            "analysis": {
                "id": "a1",
                "company_name": "Acme",
                "results": {
                    "resume_analysis": {"ats_score": 71},
                    "job_match": {"match_percentage": 70},
                    "skill_gap": [],
                    "section_status": {"resume_analysis": "available"},
                },
            },
            "analysis_id": "a1",
            "versions": [{"id": "v1"}, {"id": "v2"}, {"id": "v3"}, {"id": "v4"}],
            "delta_data": {"ats_delta": 13, "match_delta": 10, "previous_version": "v1"},
            "initial_outreach": {},
            "initial_role_prep": {},
            "initial_timeline_roadmap": {},
            "initial_self_intro": {},
            "portfolio_recommendations": [],
            "skill_radar": {},
            "supported_roles": [],
            "available_roles": [],
            "selected_role_id": "",
            "role_gap_analysis": {},
            "analysis_annotations": [],
            "keyword_highlighter": {},
            "score_explanations": {},
            "streak": {},
            "comparison": {},
            "aptitude_summary": {"has_attempts": False},
            "is_demo": False,
            "bullet_rewrites": [],
            "format_compatibility": {},
            "ats_confidence": {},
            "resume_evidence": {},
            "active_study_session": None,
            "study_weekly_data_json": "{}",
            "trend_series_json": "{}",
            "skills_comparison": {"total_skills": 10, "matched_count": 7, "missing_count": 3, "match_percentage": 70, "missing_percentage": 30},
            "study_weekly_data": {
                "total_hours": 6.5,
                "capped_count": 0,
                "topic_totals": {"coding": 3.0, "aptitude": 1.5, "interview": 1.0, "resume": 1.0},
                "chart_labels": ["Mon", "Tue"],
                "chart_series": {"coding": [2.0, 1.0], "aptitude": [1.0, 0.5], "interview": [0.5, 0.5], "resume": [0.5, 0.5]},
            },
            "csrf_token": lambda: "tok",
        }

        html_rise = tpl.render(
            trend_series={
                "labels": ["v1", "v2", "v3", "v4"],
                "dates": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
                "ats_scores": [58, 62, 67, 71],
                "match_scores": [50, 55, 62, 70],
                "gap_counts": [6, 5, 4, 3],
                "filenames": ["a.pdf"] * 4,
            },
            **common_kwargs,
        )
        soup = BeautifulSoup(html_rise, "html.parser")
        trend_summary = soup.find(id="progressTrendSummary").get_text(" ", strip=True)
        self.assertIn("ATS score rose from 58 to 71 over 4 analyses", trend_summary)
        self.assertEqual(soup.find(id="progressTrendChart").get("aria-describedby"), "progressTrendSummary")

        weekly_summary = soup.find(id="weeklyStudyChartSummary").get_text(" ", strip=True)
        self.assertIn("Logged 6.5 hrs over 2 days", weekly_summary)
        weekly_table = soup.find(id="weeklyStudyTable")
        self.assertIsNotNone(weekly_table)
        self.assertIn("2.0 hrs", weekly_table.get_text())

        # Audit weekly study and progress trend chart containers for structural a11y rules
        weekly_wrapper_html = (
            "<html lang='en'><head><title>Chart Audit</title></head><body>"
            f"{soup.find(id='weeklyStudyTableWrapper')}{soup.find(id='progressTrendTableWrapper')}"
            f"{soup.find(id='btnToggleWeeklyStudyTable')}{soup.find(id='btnToggleProgressTrendTable')}"
            "</body></html>"
        )
        violations = audit_html_accessibility(weekly_wrapper_html, page_name="/dashboard")
        self.assertEqual(violations, [])

        # Re-render with declining trend data and verify summary updates accordingly
        html_drop = tpl.render(
            trend_series={
                "labels": ["v1", "v2"],
                "dates": ["2026-01-01", "2026-01-05"],
                "ats_scores": [82, 74],
                "match_scores": [80, 72],
                "gap_counts": [2, 4],
                "filenames": ["a.pdf", "b.pdf"],
            },
            **common_kwargs,
        )
        soup_drop = BeautifulSoup(html_drop, "html.parser")
        drop_summary = soup_drop.find(id="progressTrendSummary").get_text(" ", strip=True)
        self.assertIn("ATS score dropped from 82 to 74 over 2 analyses", drop_summary)

    def test_compare_and_interview_and_admin_chart_summaries_render(self):
        from bs4 import BeautifulSoup

        cmp_tpl = self.env.get_template("compare_previous.html")
        trend_pts = [
            {"version": "v1", "date": "2026-01-01", "ats_score": 58},
            {"version": "v2", "date": "2026-01-02", "ats_score": 62},
            {"version": "v3", "date": "2026-01-03", "ats_score": 67},
            {"version": "v4", "date": "2026-01-04", "ats_score": 71},
        ]
        cmp_html = cmp_tpl.render(
            comparison={
                "has_previous": True,
                "score_difference": 13,
                "badge_class": "success",
                "badge_text": "+13 pts",
                "current_version": 4,
                "previous_version": 3,
                "target_role": "SDE",
                "company_name": "Acme",
                "ats_delta": 13,
                "match_delta": 10,
                "current_ats": 71,
                "previous_ats": 58,
                "current_match": 75,
                "previous_match": 65,
                "newly_matched_keywords": [],
                "resolved_gaps": [],
                "persistent_gaps": [],
                "trend_chart": trend_pts,
            },
            trend_chart=trend_pts,
            analysis_id="cmp_1",
        )
        cmp_soup = BeautifulSoup(cmp_html, "html.parser")
        self.assertIn(
            "ATS score rose from 58 to 71 over 4 analyses",
            cmp_soup.find(id="atsTrendSummary").get_text(" ", strip=True),
        )
        self.assertEqual(cmp_soup.find(id="atsTrendCanvas").get("aria-describedby"), "atsTrendSummary")

        hist_tpl = self.env.get_template("interview_history.html")
        hist_html = hist_tpl.render(
            analytics={
                "score_trend": [
                    {"company": "Alpha", "date": "2026-02-01", "score": 60},
                    {"company": "Beta", "date": "2026-02-05", "score": 84},
                ],
                "technical_average": 72,
                "hr_average": 75,
                "behavioral_average": 70,
                "strengths": [],
                "weaknesses": [],
            },
            sessions=[],
        )
        hist_soup = BeautifulSoup(hist_html, "html.parser")
        self.assertIn(
            "Mock interview score rose from 60% to 84% across 2 sessions",
            hist_soup.find(id="scoreTrendSummary").get_text(" ", strip=True),
        )
        self.assertEqual(hist_soup.find(id="scoreTrendChart").get("aria-describedby"), "scoreTrendSummary")

        usage_tpl = self.env.get_template("admin_feature_usage.html")
        usage_html = usage_tpl.render(
            summary={
                "enabled": True,
                "days": 7,
                "total_events": 42,
                "dates": ["2026-02-01"],
                "features": [
                    {"feature_key": "analysis", "label": "Resume Analysis", "category": "Core", "color": "#0d6efd", "daily_counts": [42], "total_count": 42}
                ],
                "daily_table_rows": [{"date": "2026-02-01", "counts": {"analysis": 42}, "total": 42}],
            }
        )
        usage_soup = BeautifulSoup(usage_html, "html.parser")
        self.assertIn(
            "Tracked 42 total feature events across 1 features over the last 7 days",
            usage_soup.find(id="featureUsageSummary").get_text(" ", strip=True),
        )
        self.assertEqual(usage_soup.find(id="featureUsageChart").get("aria-describedby"), "featureUsageSummary")


if __name__ == "__main__":
    unittest.main()
