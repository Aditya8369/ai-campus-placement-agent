import os
import sys
import unittest
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
from jinja2 import ChainableUndefined, Environment, FileSystemLoader, select_autoescape
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from utils.seo_service import (  # noqa: E402
    DEFAULT_OG_IMAGE_PATH,
    INDEX_ROBOTS_CONTENT,
    NOINDEX_ROBOTS_CONTENT,
    PUBLIC_SITEMAP_PAGES,
    SITEMAP_XML_NAMESPACE,
    SitemapEntry,
    build_robots_txt,
    build_seo_metadata,
    build_sitemap_xml,
    is_private_path,
)

try:
    from routes import create_app  # noqa: E402

    HAS_FLASK = True
except ImportError:
    create_app = None
    HAS_FLASK = False


def _make_jinja_env(*, lenient: bool = False) -> Environment:
    """Create a standalone Jinja2 environment capable of rendering app templates."""
    templates_dir = os.path.join(REPO_ROOT, "templates")
    kwargs = {}
    if lenient:
        kwargs["undefined"] = ChainableUndefined
    env = Environment(
        loader=FileSystemLoader(templates_dir),
        autoescape=select_autoescape(["html", "xml"]),
        **kwargs,
    )

    def _stub_url_for(endpoint: str, **values) -> str:
        if endpoint == "static":
            filename = values.get("filename", "")
            return f"/static/{filename.lstrip('/')}"
        return f"/{endpoint}"

    env.globals.update(
        url_for=_stub_url_for,
        csrf_token=lambda: "test-csrf-token",
        get_flashed_messages=lambda with_categories=False: [],
        _t=lambda key, default=None, **kwargs: default if default is not None else key,
        is_enabled=lambda flag, user=None, default=None: False,
        is_feature_enabled=lambda flag, user=None, default=None: False,
        rate_limit_status=lambda *a, **kw: {"remaining": 5, "limit": 5, "reset_seconds": 0},
        should_require_captcha=lambda *a, **kw: False,
        captcha_enabled=False,
        is_authenticated=False,
        current_locale="en",
        supported_locales=["en"],
        locale_names={"en": "English"},
        active_announcements=[],
        session_timeout_seconds=1800,
        session_warning_seconds=120,
        seo_base_url="https://placement.example.edu",
        branding={
            "product_name": "AI Campus Placement Agent",
            "short_name": "AI Campus",
            "primary_color": "#2563eb",
            "college_name": "",
            "logo_url": "",
        },
        whats_new={"entries": [], "unseen_count": 0, "has_unseen": False},
        request=type("Req", (), {"path": "/", "endpoint": "index", "url_root": "https://placement.example.edu/", "args": {}})(),
        session={},
    )
    env.filters["safe_url"] = lambda u: u or ""
    env.filters["is_safe_url"] = lambda u: bool(u)
    env.filters["safe_notes"] = lambda s: s or ""
    env.filters["safe_text"] = lambda s: s or ""
    env.filters["sanitize_html"] = lambda s: s or ""
    env.filters["safe_break"] = lambda s: s or ""
    env.filters["format_date_ist"] = lambda v: str(v or "")
    env.filters["format_datetime_ist"] = lambda v: str(v or "")
    env.filters["format_time_ist"] = lambda v: str(v or "")
    env.filters["format_inr"] = lambda v: str(v or "")
    env.filters["format_lpa"] = lambda v: str(v or "")
    return env


class TestSocialPreviewAsset(unittest.TestCase):
    def test_og_preview_image_exists_and_is_valid_png(self):
        rel = DEFAULT_OG_IMAGE_PATH.lstrip("/")
        img_path = os.path.join(REPO_ROOT, rel)
        self.assertTrue(os.path.isfile(img_path), f"Missing preview image at {img_path}")
        self.assertGreater(os.path.getsize(img_path), 1024)
        with Image.open(img_path) as im:
            self.assertEqual(im.format, "PNG")
            self.assertEqual(im.size, (1200, 630))


class TestRobotsAndSitemapService(unittest.TestCase):
    def test_robots_txt_allows_public_and_blocks_private_routes(self):
        txt = build_robots_txt("https://campus.example.com/")
        self.assertIn("User-agent: *", txt)
        self.assertIn("Allow: /", txt)
        for blocked in ("/login", "/register", "/dashboard", "/admin", "/api/", "/profile"):
            self.assertIn(f"Disallow: {blocked}", txt)
        self.assertIn("Sitemap: https://campus.example.com/sitemap.xml", txt)

    def test_sitemap_xml_contains_public_pages_and_excludes_private_routes(self):
        xml_text = build_sitemap_xml("https://campus.example.com")
        root = ET.fromstring(xml_text)
        ns = {"sm": SITEMAP_XML_NAMESPACE}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]

        self.assertIn("https://campus.example.com/", locs)
        self.assertIn("https://campus.example.com/aptitude", locs)
        self.assertIn("https://campus.example.com/privacy", locs)
        self.assertIn("https://campus.example.com/terms", locs)
        self.assertEqual(len(locs), len(PUBLIC_SITEMAP_PAGES))

        for loc in locs:
            for forbidden in ("/login", "/register", "/dashboard", "/admin", "/api", "/profile", "/history"):
                self.assertNotIn(forbidden, loc)

    def test_sitemap_filters_out_private_entries_even_if_provided(self):
        custom = list(PUBLIC_SITEMAP_PAGES[:2]) + [
            SitemapEntry("/login", "never", "0.1", "Login", "Private login"),
            SitemapEntry("/dashboard", "never", "0.1", "Dashboard", "Private dashboard"),
            SitemapEntry("/api/health", "never", "0.1", "API", "Private api"),
        ]
        xml_text = build_sitemap_xml("https://campus.example.com", entries=custom)
        root = ET.fromstring(xml_text)
        ns = {"sm": SITEMAP_XML_NAMESPACE}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]
        self.assertEqual(
            locs,
            ["https://campus.example.com/", "https://campus.example.com/aptitude"],
        )

    def test_private_path_classification_and_metadata_defaults(self):
        for public_path in ("/", "/aptitude", "/resume/templates", "/contributors", "/status", "/privacy", "/terms", "/u/alice"):
            self.assertFalse(is_private_path(public_path), f"{public_path} should not be private")

        for private_path in ("/dashboard", "/dashboard/123", "/login", "/register", "/profile", "/admin/users", "/api/v1/health", "/history"):
            self.assertTrue(is_private_path(private_path), f"{private_path} should be private")

        pub_meta = build_seo_metadata(path="/aptitude", base_url="https://campus.example.com")
        self.assertFalse(pub_meta["noindex"])
        self.assertEqual(pub_meta["robots"], INDEX_ROBOTS_CONTENT)
        self.assertEqual(pub_meta["canonical_url"], "https://campus.example.com/aptitude")
        self.assertEqual(pub_meta["og_image"], "https://campus.example.com/static/images/og-preview.png")
        self.assertIn("Aptitude", pub_meta["title"])

        priv_meta = build_seo_metadata(path="/dashboard", base_url="https://campus.example.com")
        self.assertTrue(priv_meta["noindex"])
        self.assertEqual(priv_meta["robots"], NOINDEX_ROBOTS_CONTENT)


class TestTemplateSeoRendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = _make_jinja_env()
        cls.lenient_env = _make_jinja_env(lenient=True)

    def _render_soup(self, template_name: str, *, lenient: bool = False, **context) -> BeautifulSoup:
        env = self.lenient_env if lenient else self.env
        tmpl = env.get_template(template_name)
        html = tmpl.render(**context)
        return BeautifulSoup(html, "html.parser")

    def test_public_templates_render_page_specific_seo_og_and_twitter_tags(self):
        cases = [
            (
                "index.html",
                "https://placement.example.edu/",
                "Virtual Placement Mentor",
                {
                    "companies": [],
                    "role_templates": [],
                    "saved_job_descriptions": [],
                    "stored_resumes": [],
                    "walkthrough_steps": [],
                    "walkthrough_dismissed": True,
                },
            ),
            (
                "aptitude.html",
                "https://placement.example.edu/aptitude",
                "Aptitude",
                {
                    "summary": {
                        "total_attempts": 0,
                        "average_score": 0,
                        "has_attempts": False,
                        "best_score": 0,
                        "weak_topics": [],
                    },
                    "weak_topics": [],
                    "recent_attempts": [],
                    "categories": [],
                },
            ),
            (
                "companies.html",
                "https://placement.example.edu/companies",
                "Company Hiring",
                {"companies": [], "filters": {}},
            ),
            (
                "coding_practice.html",
                "https://placement.example.edu/coding-practice",
                "Coding Practice",
                {
                    "student_id": "s1",
                    "data": {
                        "recommendations": [],
                        "weak_topics": [],
                        "stats": {},
                        "bookmarks": [],
                    },
                    "problems": [],
                    "topics": [],
                    "categories": [],
                },
            ),
            (
                "contributors.html",
                "https://placement.example.edu/contributors",
                "Contributors",
                {"contributors": [], "total": 0},
            ),
            (
                "privacy.html",
                "https://placement.example.edu/privacy",
                "Privacy",
                {"feature_usage_counters": [], "feature_usage_enabled": False},
            ),
            (
                "terms.html",
                "https://placement.example.edu/terms",
                "Terms",
                {"terms_version": "1.0", "contact_email": "support@example.com"},
            ),
        ]

        seen_titles = set()
        seen_descriptions = set()

        for tpl_name, expected_canonical, expected_kw, ctx in cases:
            with self.subTest(template=tpl_name):
                soup = self._render_soup(tpl_name, **ctx)
                title_tag = soup.find("title")
                self.assertIsNotNone(title_tag)
                self.assertTrue(title_tag.get_text(strip=True))

                robots = soup.find("meta", attrs={"name": "robots"})
                self.assertIsNotNone(robots)
                self.assertEqual(robots["content"], INDEX_ROBOTS_CONTENT)

                desc = soup.find("meta", attrs={"name": "description"})
                self.assertIsNotNone(desc)
                self.assertGreater(len(desc["content"].strip()), 20)

                canonical = soup.find("link", attrs={"rel": "canonical"})
                self.assertIsNotNone(canonical)
                self.assertEqual(canonical["href"], expected_canonical)

                og_title = soup.find("meta", attrs={"property": "og:title"})
                og_desc = soup.find("meta", attrs={"property": "og:description"})
                og_url = soup.find("meta", attrs={"property": "og:url"})
                og_image = soup.find("meta", attrs={"property": "og:image"})
                og_type = soup.find("meta", attrs={"property": "og:type"})

                for tag in (og_title, og_desc, og_url, og_image, og_type):
                    self.assertIsNotNone(tag)
                    self.assertTrue(tag["content"].strip())

                self.assertIn(expected_kw, og_title["content"])
                self.assertEqual(og_url["content"], expected_canonical)
                self.assertEqual(
                    og_image["content"],
                    "https://placement.example.edu/static/images/og-preview.png",
                )

                tw_card = soup.find("meta", attrs={"name": "twitter:card"})
                tw_title = soup.find("meta", attrs={"name": "twitter:title"})
                tw_desc = soup.find("meta", attrs={"name": "twitter:description"})
                tw_image = soup.find("meta", attrs={"name": "twitter:image"})
                self.assertEqual(tw_card["content"], "summary_large_image")
                self.assertEqual(tw_title["content"], og_title["content"])
                self.assertEqual(tw_desc["content"], og_desc["content"])
                self.assertEqual(tw_image["content"], og_image["content"])

                seen_titles.add(og_title["content"])
                seen_descriptions.add(og_desc["content"])

        self.assertEqual(len(seen_titles), len(cases))
        self.assertEqual(len(seen_descriptions), len(cases))

    def test_private_templates_render_noindex_and_omit_canonical_and_og_tags(self):
        private_cases = [
            ("login.html", {"unverified_email": None}),
            ("register.html", {}),
            (
                "dashboard.html",
                {
                    "analysis": {
                        "id": "demo-1",
                        "match_score": 80,
                        "ats_score": 78,
                        "role": "Software Engineer",
                        "target_role": "Software Engineer",
                        "company": "Acme",
                        "company_name": "Acme",
                        "job_description": "None provided. Assume general software development engineer role.",
                        "results": {
                            "resume_analysis": {"ats_score": 78, "strengths": [], "weaknesses": [], "formatting_issues": [], "suggestions": []},
                            "job_match": {
                                "match_percentage": 80,
                                "matched_skills": [],
                                "missing_skills": [],
                                "top_5_resume_changes": [],
                                "company_benchmark": {"assessment": "Good fit", "guidance": "Keep practicing", "target_ats": 75, "target_match": 65},
                            },
                            "overall_recommendation_summary": "Good fit.",
                            "skill_gap": [],
                            "roadmap": [],
                            "interview_prep": [],
                            "coding_questions": [],
                        },
                        "matched_skills": [],
                        "missing_skills": [],
                        "skill_gaps": [],
                        "recommendations": [],
                        "strengths": [],
                        "weaknesses": [],
                    },
                    "readiness_summary": {
                        "ats_score": 78,
                        "match_percentage": 80,
                        "has_custom_jd": False,
                        "skill_gaps_count": 0,
                        "readiness_status": "Placement Ready",
                        "readiness_badge": "success",
                        "readiness_icon": "fa-circle-check",
                        "status_summary": "Ready",
                        "next_step_text": "Practice mock interviews",
                        "target_ats": 75,
                        "target_match": 65,
                        "top_recommendations": [],
                    },
                    "companies": [],
                    "student_id": "s1",
                    "applications": [],
                    "resume_versions": [],
                    "versions": [],
                    "delta_data": {
                        "badge_class": "secondary",
                        "badge_text": "Initial baseline",
                        "ats_delta": 0,
                        "ats_current": 78,
                        "ats_previous": None,
                        "match_delta": 0,
                        "match_current": 80,
                        "match_previous": None,
                        "newly_matched_keywords": [],
                        "current_version": 1,
                        "resolved_skill_gaps": [],
                        "remaining_skill_gaps": [],
                    },
                    "trend_series_json": "{}",
                    "is_owner": True,
                },
            ),
            (
                "admin_users.html",
                {
                    "users": [],
                    "stats": {},
                    "query": "",
                    "role_filter": "",
                    "status_filter": "",
                    "page": 1,
                    "total_pages": 1,
                    "per_page": 20,
                },
            ),
            (
                "admin_backup_verification.html",
                {
                    "summary": {
                        "total_checks": 0,
                        "corrupt_backups_count": 0,
                        "healthy_backups_count": 0,
                        "last_verified_at": "N/A",
                        "recent_checks": [],
                    }
                },
            ),
        ]

        for tpl_name, ctx in private_cases:
            with self.subTest(template=tpl_name):
                soup = self._render_soup(tpl_name, lenient=(tpl_name == "dashboard.html"), **ctx)
                robots = soup.find("meta", attrs={"name": "robots"})
                self.assertIsNotNone(robots)
                self.assertEqual(robots["content"], NOINDEX_ROBOTS_CONTENT)
                self.assertIsNone(soup.find("link", attrs={"rel": "canonical"}))
                self.assertIsNone(soup.find("meta", attrs={"property": "og:title"}))
                self.assertIsNone(soup.find("meta", attrs={"name": "twitter:card"}))

    def test_dashboard_alias_on_index_template_marks_noindex_from_seo_context(self):
        dashboard_seo = build_seo_metadata(
            path="/dashboard",
            base_url="https://placement.example.edu",
        )
        soup = self._render_soup(
            "index.html",
            seo=dashboard_seo,
            companies=[],
            role_templates=[],
            saved_job_descriptions=[],
            stored_resumes=[],
            walkthrough_steps=[],
            walkthrough_dismissed=True,
        )
        robots = soup.find("meta", attrs={"name": "robots"})
        self.assertIsNotNone(robots)
        self.assertEqual(robots["content"], NOINDEX_ROBOTS_CONTENT)
        self.assertIsNone(soup.find("link", attrs={"rel": "canonical"}))
        self.assertIsNone(soup.find("meta", attrs={"property": "og:title"}))


@unittest.skipUnless(HAS_FLASK, "Flask application dependencies not installed")
class TestFlaskSeoRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        cls.client = cls.app.test_client()

    def test_robots_and_sitemap_routes(self):
        robots_resp = self.client.get("/robots.txt")
        self.assertEqual(robots_resp.status_code, 200)
        self.assertIn("text/plain", robots_resp.content_type)
        robots_body = robots_resp.get_data(as_text=True)
        self.assertIn("Disallow: /login", robots_body)
        self.assertIn("Disallow: /dashboard", robots_body)
        self.assertIn("Disallow: /api/", robots_body)
        self.assertIn("/sitemap.xml", robots_body)

        sitemap_resp = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap_resp.status_code, 200)
        self.assertIn("application/xml", sitemap_resp.content_type)
        root = ET.fromstring(sitemap_resp.get_data(as_text=True))
        ns = {"sm": SITEMAP_XML_NAMESPACE}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]
        self.assertTrue(any(loc.endswith("/") for loc in locs))
        for loc in locs:
            self.assertNotIn("/login", loc)
            self.assertNotIn("/dashboard", loc)
            self.assertNotIn("/api/", loc)

    def test_public_and_private_route_headers_and_tags(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        soup = BeautifulSoup(home.get_data(as_text=True), "html.parser")
        self.assertEqual(soup.find("meta", attrs={"name": "robots"})["content"], INDEX_ROBOTS_CONTENT)
        self.assertIsNotNone(soup.find("meta", attrs={"property": "og:image"}))

        login = self.client.get("/login")
        self.assertEqual(login.status_code, 200)
        self.assertIn("noindex", login.headers.get("X-Robots-Tag", ""))
        login_soup = BeautifulSoup(login.get_data(as_text=True), "html.parser")
        self.assertEqual(login_soup.find("meta", attrs={"name": "robots"})["content"], NOINDEX_ROBOTS_CONTENT)


if __name__ == "__main__":
    unittest.main()
