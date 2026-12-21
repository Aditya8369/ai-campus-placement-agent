"""
Tests for Career Fair QR Code & Printable Card for Shareable Links (#2378).
"""

from pathlib import Path
import re
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]

try:
    from jinja2 import Environment

    _HAS_JINJA2 = True
except Exception:
    _HAS_JINJA2 = False

try:
    from app import app
    from utils.database import init_db
    from utils.public_portfolio_service import PublicPortfolioService, ensure_portfolio_tables
    from utils.shared_reports_service import (
        create_shared_report_link,
        get_shared_report_by_token,
        init_shared_links_table,
        revoke_shared_link,
    )

    _HAS_FLASK_RUNTIME = True
except Exception as exc:
    _HAS_FLASK_RUNTIME = False
    _RUNTIME_IMPORT_ERR = str(exc)


class TestShareQrAssetsAndTemplates(unittest.TestCase):
    def test_client_side_qr_module_has_no_backend_storage_and_exports_actions(self):
        js_path = REPO_ROOT / "static" / "js" / "qr_share_card.js"
        self.assertTrue(js_path.exists())
        source = js_path.read_text(encoding="utf-8")

        self.assertIn("function encodeTextToMatrix", source)
        self.assertIn("function renderSvgString", source)
        self.assertIn("function downloadPng", source)
        self.assertIn("function printCard", source)
        self.assertIn('toDataURL("image/png")', source)
        self.assertIn("qr-printing-active", source)
        # Ensure QR generation stays 100% client-side with zero network persistence calls
        self.assertNotIn("fetch(", source)
        self.assertNotIn("XMLHttpRequest", source)

    def test_portfolio_settings_template_exposes_warning_png_and_print_card(self):
        tpl_path = REPO_ROOT / "templates" / "portfolio_settings.html"
        html = tpl_path.read_text(encoding="utf-8")

        self.assertIn("qr_share_card.js", html)
        self.assertIn("portfolioPublicWarning", html)
        self.assertIn("Public Link Warning:", html)
        self.assertIn("btnDownloadPortfolioQrPng", html)
        self.assertIn("btnPrintPortfolioQrCard", html)
        self.assertIn("portfolioQrPrivateNotice", html)

    def test_dashboard_template_exposes_qr_controls_for_share_modals(self):
        tpl_path = REPO_ROOT / "templates" / "dashboard.html"
        html = tpl_path.read_text(encoding="utf-8")

        self.assertIn("qr_share_card.js", html)
        self.assertIn("mentorSharePublicWarning", html)
        self.assertIn("btnDownloadMentorQrPng", html)
        self.assertIn("btnPrintMentorQrCard", html)
        self.assertIn("btnDownloadProfileQrPng", html)
        self.assertIn("btnPrintProfileQrCard", html)
        self.assertIn("btn-share-row-png", html)
        self.assertIn("btn-share-row-print", html)

    def test_print_stylesheet_supports_qr_card_printing_mode(self):
        print_css = (REPO_ROOT / "static" / "css" / "print.css").read_text(encoding="utf-8")
        screen_css = (REPO_ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")

        self.assertIn("body.qr-printing-active", print_css)
        self.assertIn(".qr-print-card", print_css)
        self.assertIn(".qr-print-card-url", print_css)
        self.assertIn(".qr-print-card-sheet", screen_css)
        self.assertIn(".qr-preview-box", screen_css)

    @unittest.skipUnless(_HAS_JINJA2, "jinja2 is not installed in this environment")
    def test_modified_templates_parse_cleanly_in_jinja2(self):
        env = Environment()
        for rel_path in ("templates/portfolio_settings.html", "templates/dashboard.html"):
            source = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            env.parse(source)


class TestShareLinkRevocationRuntime(unittest.TestCase):
    @unittest.skipUnless(
        _HAS_FLASK_RUNTIME,
        f"Flask/db runtime unavailable locally: {_RUNTIME_IMPORT_ERR if not _HAS_FLASK_RUNTIME else ''}",
    )
    def test_revoking_shared_report_or_unpublishing_portfolio_disables_qr_target(self):
        import config
        import tempfile

        with tempfile.TemporaryDirectory() as tmpdir:
            config.DATABASE_PATH = f"{tmpdir}/test_qr_share.db"
            init_db()
            ensure_portfolio_tables()
            init_shared_links_table()

            # 1. Published portfolio slug works, unpublishing invalidates the exact QR target
            settings = PublicPortfolioService.save_portfolio_settings(
                "qr-student-1",
                {"display_name": "Test Student", "show_name": True},
                publish=True,
            )
            slug = settings["slug"]
            self.assertIsNotNone(PublicPortfolioService.get_published_portfolio_by_slug(slug))

            app.config["TESTING"] = True
            with app.test_client() as client:
                ok_resp = client.get(f"/u/{slug}")
                self.assertEqual(ok_resp.status_code, 200)

                PublicPortfolioService.unpublish_portfolio("qr-student-1")
                revoked_resp = client.get(f"/u/{slug}")
                self.assertEqual(revoked_resp.status_code, 404)

            # 2. Read-only analysis share link opens cleanly, revoking stops it from working
            from utils.database import get_db_connection

            conn = get_db_connection()
            conn.execute(
                """
                INSERT INTO analyses (id, student_id, resume_filename, company_name, job_description, results_json)
                VALUES ('qr-aid-1', 'qr-student-1', 'cv.pdf', 'Acme Corp', 'Backend', '{}')
                """
            )
            conn.commit()
            conn.close()

            created = create_shared_report_link("qr-aid-1", "qr-student-1", "7d")
            token = re.sub(r"^/shared/report/", "", created["share_url"])
            self.assertTrue(get_shared_report_by_token(token)["valid"])

            with app.test_client() as client:
                before_revoke = client.get(created["share_url"])
                self.assertEqual(before_revoke.status_code, 200)

                revoke_shared_link(created["share_id"], "qr-student-1")
                after_revoke = client.get(created["share_url"])
                self.assertEqual(after_revoke.status_code, 404)


if __name__ == "__main__":
    unittest.main()
