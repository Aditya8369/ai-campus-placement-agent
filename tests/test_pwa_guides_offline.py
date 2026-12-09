import json
from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent


class PwaGuidesOfflineTests(unittest.TestCase):
    def test_manifest_is_valid_and_installable(self):
        manifest_path = REPO_ROOT / "static" / "manifest.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("display"), "standalone")
        self.assertEqual(manifest.get("start_url"), "/")
        sizes = {icon.get("sizes") for icon in manifest.get("icons", [])}
        self.assertIn("192x192", sizes)
        self.assertIn("512x512", sizes)

    def test_service_worker_caches_static_guides_and_excludes_personal_data(self):
        sw_text = (REPO_ROOT / "static" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("PRECACHE_ASSETS", sw_text)
        self.assertIn("/companies", sw_text)
        self.assertIn("/offline", sw_text)
        self.assertIn("PERSONAL_ROUTES", sw_text)
        self.assertIn("/dashboard", sw_text)
        self.assertIn("/profile", sw_text)
        self.assertIn("caches.delete", sw_text)


if __name__ == "__main__":
    unittest.main()
