"""Tests for CDN Subresource Integrity (SRI), version pinning, and page compatibility (#2064)."""

import importlib.util
import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.sri_validator import (  # noqa: E402
    KNOWN_CDN_SRI_HASHES,
    SRI_EXEMPT_SECURITY_WIDGET_URLS,
    check_tag_sri,
    is_version_pinned,
    scan_template_content,
    scan_templates_directory,
)

HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestCdnSriHardening2064(unittest.TestCase):
    """Verify every CDN script/stylesheet has pinned versions, integrity, and crossorigin."""

    def test_all_templates_pass_sri_validator(self):
        templates_dir = REPO_ROOT / "templates"
        violations, stats = scan_templates_directory(templates_dir)
        self.assertGreater(stats["scanned_files"], 0)
        self.assertGreater(stats["external_tags"], 0)
        self.assertEqual(
            violations,
            [],
            f"Found {len(violations)} SRI violations: {violations[:5]}",
        )

    def test_scaffolding_and_generated_html_reports_include_sri(self):
        scaffold_src = (REPO_ROOT / "scripts" / "new_blueprint_module.py").read_text(encoding="utf-8")
        scaffold_violations = scan_template_content(scaffold_src, filename="new_blueprint_module.py")
        self.assertEqual(scaffold_violations, [])

        zap_src = (REPO_ROOT / "utils" / "zap_scanner.py").read_text(encoding="utf-8")
        zap_violations = scan_template_content(zap_src, filename="zap_scanner.py")
        self.assertEqual(zap_violations, [])

    def test_rejects_missing_integrity_crossorigin_unpinned_or_tampered_hashes(self):
        missing_int = '<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js" crossorigin="anonymous"></script>'
        self.assertTrue(any("integrity" in e.lower() for e in scan_template_content(missing_int)[0]["errors"]))

        missing_co = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" integrity="sha384-9ndCyUaIbzAi2FUVXJi0CjmCapSmO7SnpJef0486qhLnuZ2cdeRhO02iuK6FUUVM">'
        self.assertTrue(any("crossorigin" in e.lower() for e in scan_template_content(missing_co)[0]["errors"]))

        latest_cdn = '<script src="https://cdn.jsdelivr.net/npm/chart.js@latest/dist/chart.umd.min.js" integrity="sha384-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" crossorigin="anonymous"></script>'
        self.assertTrue(any("Unpinned" in e for e in scan_template_content(latest_cdn)[0]["errors"]))

        tampered = '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" integrity="sha384-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" crossorigin="anonymous">'
        self.assertTrue(any("Mismatched" in e for e in scan_template_content(tampered)[0]["errors"]))

    def test_version_pinning_checks_and_known_hashes_coverage(self):
        self.assertFalse(is_version_pinned("https://cdn.example.com/lib/latest/app.js")[0])
        self.assertFalse(is_version_pinned("https://cdn.jsdelivr.net/npm/bootstrap@5/dist/css/bootstrap.min.css")[0])
        self.assertTrue(is_version_pinned("https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css")[0])

        for url, digest in KNOWN_CDN_SRI_HASHES.items():
            tag = f'<script src="{url}" integrity="{digest}" crossorigin="anonymous"></script>'
            self.assertEqual(check_tag_sri(tag, url), [])

    def test_security_captcha_exemption_is_exact_match_only(self):
        for exempt_url in SRI_EXEMPT_SECURITY_WIDGET_URLS:
            self.assertEqual(check_tag_sri(f'<script src="{exempt_url}"></script>', exempt_url), [])
        lookalike = "https://challenges.cloudflare.com/turnstile/v0/api.js?evil=1"
        self.assertTrue(len(check_tag_sri(f'<script src="{lookalike}"></script>', lookalike)) > 0)


@unittest.skipUnless(HAS_FLASK, "Flask runtime required for live page and strict hash rendering checks")
class TestRenderedPagesStrictHashes2064(unittest.TestCase):
    """Verify live rendered templates include strict SRI attributes and load under CSP."""

    def test_rendered_pages_carry_strict_sri_and_csp(self):
        from app import app

        app.config["TESTING"] = True
        with app.test_client() as client:
            for path in ("/", "/login", "/status", "/docs"):
                res = client.get(path)
                self.assertEqual(res.status_code, 200)
                body = res.get_data(as_text=True)
                self.assertEqual(scan_template_content(body, filename=path), [])


if __name__ == "__main__":
    unittest.main()
