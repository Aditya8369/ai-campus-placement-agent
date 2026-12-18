"""
Verification tests for descriptive, consistent, and unique page titles (#1990).

Acceptance criteria verified:
1. Every page template defines a title of the form `Page name – AI Campus Placement Agent`.
2. Dynamic result/company routes include the active company or result name in `<title>`.
3. All main HTML GET routes return non-empty, unique titles in the canonical format.
4. No page keeps a default or template placeholder title (or unrendered Jinja syntax).
"""

from __future__ import annotations

import html
import importlib.util
import re
import tempfile
import time
import unittest
from pathlib import Path
from typing import Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = PROJECT_ROOT / "templates"

_HAS_FLASK = importlib.util.find_spec("flask") is not None and importlib.util.find_spec("dotenv") is not None

_PARTIAL_TEMPLATES = {
    "base.html",
    "announcement_banner.html",
    "bulk_application_actions_component.html",
    "captcha_widget.html",
    "communication_feedback_component.html",
    "pagination.html",
    "placement_checklist_component.html",
    "question_explanation_component.html",
    "resume_comparison_labels_component.html",
    "shortcuts_help_modal.html",
    "voice_recording_component.html",
}

_PLACEHOLDER_PATTERNS = (
    re.compile(r"^\s*AI Campus Placement Agent\s*$", re.IGNORECASE),
    re.compile(r"^\s*document\s*(?:–.*)?$", re.IGNORECASE),
    re.compile(r"\b(untitled|test page|placeholder|todo|lorem ipsum)\b", re.IGNORECASE),
)

_EXPECTED_TITLE_SUFFIX = " – AI Campus Placement Agent"


def _extract_raw_template_title(html_text: str) -> str:
    m_block = re.search(r"\{%\s*block\s+title\s*%\}(.*?)\{%\s*endblock\s*%\}", html_text, re.S)
    if m_block:
        return re.sub(r"\s+", " ", m_block.group(1)).strip()
    m_tag = re.search(r"<title>(.*?)</title>", html_text, re.S | re.I)
    if m_tag:
        return re.sub(r"\s+", " ", m_tag.group(1)).strip()
    return ""


class TestTemplateTitles1990(unittest.TestCase):
    """Static template checks runnable in any Python environment."""

    def test_all_page_templates_follow_canonical_title_format_and_are_unique(self) -> None:
        page_files = [
            p
            for p in sorted(TEMPLATES_DIR.glob("*.html"))
            if not p.name.startswith("_") and p.name not in _PARTIAL_TEMPLATES
        ]
        page_files.append(TEMPLATES_DIR / "email" / "preview_dashboard.html")
        self.assertGreater(len(page_files), 100)

        seen_titles: Dict[str, str] = {}
        for tmpl_path in page_files:
            raw_title = _extract_raw_template_title(tmpl_path.read_text(encoding="utf-8", errors="ignore"))
            self.assertTrue(raw_title, f"Template missing <title> / title block: {tmpl_path.name}")
            self.assertIn(" – ", raw_title, f"Title must use ' – ' en-dash separator: {tmpl_path.name} -> {raw_title!r}")
            self.assertIn(
                "AI Campus Placement Agent",
                raw_title,
                f"Title must end with AI Campus Placement Agent: {tmpl_path.name} -> {raw_title!r}",
            )
            self.assertNotIn("<script", raw_title.lower(), f"HTML tag leaked into title: {tmpl_path.name}")
            for pat in _PLACEHOLDER_PATTERNS:
                self.assertIsNone(pat.search(raw_title), f"Placeholder title in {tmpl_path.name}: {raw_title!r}")

            self.assertNotIn(
                raw_title,
                seen_titles,
                f"Duplicate title between {tmpl_path.name} and {seen_titles.get(raw_title)}: {raw_title!r}",
            )
            seen_titles[raw_title] = tmpl_path.name

    def test_dynamic_result_and_company_templates_embed_context_in_title(self) -> None:
        expected_exprs = {
            "dashboard.html": "analysis.company_name",
            "interview.html": "company_name",
            "cover_letter.html": "company_name",
            "project_deep_dive.html": "company_name",
            "certificate.html": "analysis.company_name",
            "placement_report.html": "report_data.company_name",
            "shared_report_view.html": "report.company_name",
            "batch_compare.html": "comparisons",
            "notes.html": "active_note.title",
        }
        for filename, expr in expected_exprs.items():
            raw_title = _extract_raw_template_title((TEMPLATES_DIR / filename).read_text(encoding="utf-8"))
            self.assertIn(expr, raw_title, f"{filename} title should reflect active {expr}")


@unittest.skipUnless(_HAS_FLASK, "Flask/dotenv dependencies required for live HTTP route title test")
class TestRenderedRouteTitles1990(unittest.TestCase):
    """Live Flask test client checks verifying rendered HTTP `<title>` values."""

    def _extract_rendered_title(self, html_bytes: bytes) -> str:
        body = html_bytes.decode("utf-8", errors="ignore")
        match = re.search(r"<title>(.*?)</title>", body, re.S | re.I)
        self.assertIsNotNone(match, "Response HTML missing <title> element")
        raw = re.sub(r"\s+", " ", match.group(1)).strip()
        return html.unescape(raw)

    def test_main_routes_return_unique_canonical_titles_and_dynamic_company_titles(self) -> None:
        import config
        from app import app
        from db.migrations import init_db
        from utils.database import create_auth_session, create_user, get_db_connection, save_analysis
        from werkzeug.security import generate_password_hash

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "titles_test.db"
            orig_db = config.DATABASE_PATH
            orig_testing = app.config.get("TESTING")
            orig_csrf = app.config.get("WTF_CSRF_ENABLED")
            orig_login = app.config.get("ENFORCE_LOGIN_IN_TESTS")

            try:
                config.DATABASE_PATH = str(db_path)
                app.config["DATABASE_PATH"] = str(db_path)
                app.config["TESTING"] = True
                app.config["WTF_CSRF_ENABLED"] = False
                app.config["ENFORCE_LOGIN_IN_TESTS"] = True

                init_db()
                user_id = "titles_test_user"
                email = "titles.user@example.invalid"
                create_user(user_id=user_id, name="Title Tester", email=email, password_hash=generate_password_hash("Pass!2026"))
                with get_db_connection() as conn:
                    conn.execute("UPDATE users SET is_verified = 1, is_active = 1 WHERE id = ?", (user_id,))
                    conn.commit()
                auth_sess = create_auth_session(user_id, "titles-test")

                analysis_id = "titles-analysis-acme-1"
                save_analysis(
                    analysis_id,
                    "synthetic_resume.pdf",
                    "Acme Robotics",
                    "Backend Engineer",
                    {
                        "resume_analysis": {"ats_score": 84, "summary": "Strong Python backend profile."},
                        "job_match": {"match_percentage": 80, "matched_skills": ["Python"], "missing_skills": []},
                        "skill_gap": [],
                        "interview_questions": {
                            "technical": ["Explain REST caching."],
                            "behavioral": ["Tell me about a team project."],
                            "hr": ["Why Acme Robotics?"],
                        },
                        "learning_roadmap": [],
                    },
                    student_id=user_id,
                )

                main_routes: List[str] = [
                    "/",
                    "/companies",
                    "/company-checklist",
                    "/history",
                    "/tracker",
                    "/calendar",
                    "/profile",
                    "/notes",
                    "/aptitude",
                    "/group-discussion",
                    "/search",
                    "/interview-experiences",
                    "/coding-practice",
                    "/outreach-generator",
                    "/resume-builder",
                    "/resume-diff",
                    "/privacy",
                    "/terms",
                    "/status",
                    "/contributors",
                ]

                rendered_titles: Dict[str, str] = {}
                with app.test_client() as client:
                    with client.session_transaction() as sess:
                        sess["user_id"] = user_id
                        sess["user_email"] = email
                        sess["user_name"] = "Title Tester"
                        sess["auth_session_id"] = auth_sess["id"]
                        sess["auth_session_token"] = auth_sess["token"]
                        sess["last_activity"] = time.time()

                    for route in main_routes:
                        resp = client.get(route, follow_redirects=False)
                        self.assertEqual(resp.status_code, 200, f"GET {route} returned {resp.status_code}")
                        title = self._extract_rendered_title(resp.data)
                        self.assertTrue(title.endswith(_EXPECTED_TITLE_SUFFIX), f"GET {route} bad title: {title!r}")
                        page_part = title[: -len(_EXPECTED_TITLE_SUFFIX)].strip()
                        self.assertTrue(page_part, f"GET {route} missing page name in title: {title!r}")
                        self.assertNotIn("{{", title)
                        self.assertNotIn("{%", title)
                        self.assertNotIn(title, rendered_titles, f"Duplicate title {title!r} on {route} and {rendered_titles.get(title)}")
                        rendered_titles[title] = route

                    # Public auth pages on unauthenticated client
                    with app.test_client() as anon:
                        for auth_route in ("/login", "/register", "/forgot-password"):
                            resp = anon.get(auth_route, follow_redirects=False)
                            self.assertEqual(resp.status_code, 200)
                            title = self._extract_rendered_title(resp.data)
                            self.assertTrue(title.endswith(_EXPECTED_TITLE_SUFFIX), f"GET {auth_route} bad title: {title!r}")
                            self.assertNotIn(title, rendered_titles, f"Duplicate title {title!r} on {auth_route}")
                            rendered_titles[title] = auth_route

                    # Dynamic result / company pages include active company name
                    for dyn_route in (
                        f"/dashboard/{analysis_id}",
                        f"/interview/{analysis_id}",
                        f"/cover-letter/{analysis_id}",
                        f"/project-deep-dive/{analysis_id}",
                    ):
                        resp = client.get(dyn_route, follow_redirects=False)
                        self.assertEqual(resp.status_code, 200, f"GET {dyn_route} returned {resp.status_code}")
                        title = self._extract_rendered_title(resp.data)
                        self.assertTrue(title.endswith(_EXPECTED_TITLE_SUFFIX), f"GET {dyn_route} bad title: {title!r}")
                        self.assertIn("Acme Robotics", title, f"GET {dyn_route} missing company name in title: {title!r}")
            finally:
                config.DATABASE_PATH = orig_db
                if orig_testing is not None:
                    app.config["TESTING"] = orig_testing
                if orig_csrf is not None:
                    app.config["WTF_CSRF_ENABLED"] = orig_csrf
                if orig_login is not None:
                    app.config["ENFORCE_LOGIN_IN_TESTS"] = orig_login


if __name__ == "__main__":
    unittest.main()
