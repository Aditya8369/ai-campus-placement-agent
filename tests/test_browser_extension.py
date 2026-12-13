import json
from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = REPO_ROOT / "browser_extension"


class BrowserExtensionTests(unittest.TestCase):
    def test_manifest_has_narrowest_permissions_and_no_background_or_history(self):
        manifest = json.loads((EXT_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("manifest_version"), 3)
        perms = set(manifest.get("permissions", []))
        self.assertEqual(perms, {"activeTab", "scripting", "storage"})
        self.assertNotIn("history", perms)
        self.assertNotIn("tabs", perms)
        self.assertNotIn("<all_urls>", manifest.get("host_permissions", []))
        self.assertNotIn("content_scripts", manifest)
        self.assertNotIn("background", manifest)

    def test_extractor_supports_multiple_popular_job_sites_and_selection(self):
        extractor_js = (EXT_DIR / "extractor.js").read_text(encoding="utf-8")
        self.assertIn("getSelection", extractor_js)
        self.assertIn(".jobs-description__content", extractor_js)
        self.assertIn("#jobDescriptionText", extractor_js)
        self.assertIn("#internship_details", extractor_js)
        self.assertIn(".job-desc", extractor_js)

    def test_popup_acts_only_on_explicit_click_and_targets_only_configured_app_url(self):
        popup_js = (EXT_DIR / "popup.js").read_text(encoding="utf-8")
        self.assertIn('addEventListener("click"', popup_js)
        self.assertIn("parsed.origin + \"/?job_description=\"", popup_js)
        self.assertNotIn("chrome.history", popup_js)
        self.assertNotIn("fetch(", popup_js)

    def test_readme_documents_every_permission_and_app_supports_prefill(self):
        ext_readme = (EXT_DIR / "README.md").read_text(encoding="utf-8")
        for perm in ("activeTab", "scripting", "storage"):
            self.assertIn(perm, ext_readme)
        self.assertIn("LinkedIn", ext_readme)
        self.assertIn("Indeed", ext_readme)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("prefill_job_description", analysis_py)
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("prefill_job_description", index_html)


if __name__ == "__main__":
    unittest.main()
