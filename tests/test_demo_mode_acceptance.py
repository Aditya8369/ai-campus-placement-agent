import os
from pathlib import Path
import unittest

from utils.demo_mode import (
    SYNTHETIC_SAMPLE_RESUME_TEXT,
    get_synthetic_sample_analysis,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class DemoModeAcceptanceTests(unittest.TestCase):
    def test_sample_resume_contains_no_real_personal_data(self):
        self.assertIn("ALEX CHEN", SYNTHETIC_SAMPLE_RESUME_TEXT)
        self.assertIn("@example.com", SYNTHETIC_SAMPLE_RESUME_TEXT)
        self.assertIn("(555) 019-2834", SYNTHETIC_SAMPLE_RESUME_TEXT)
        self.assertNotIn("@gmail.com", SYNTHETIC_SAMPLE_RESUME_TEXT)

    def test_demo_falls_back_to_sample_output_without_api_key_and_marks_sample(self):
        old_key = os.environ.pop("GEMINI_API_KEY", None)
        try:
            sample = get_synthetic_sample_analysis()
            self.assertTrue(sample.get("is_demo"))
            self.assertIn("sample", sample.get("demo_label", "").lower())
            self.assertIn("results", sample)
            self.assertIn("resume_analysis", sample["results"])
        finally:
            if old_key is not None:
                os.environ["GEMINI_API_KEY"] = old_key

    def test_one_click_demo_button_and_route_exist(self):
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Try with a sample resume", index_html)
        self.assertIn('id="btnTrySampleResume"', index_html)
        self.assertIn("demo_mode_view", index_html)

        analysis_py = (REPO_ROOT / "routes" / "analysis.py").read_text(encoding="utf-8")
        self.assertIn("def demo_mode_view", analysis_py)


if __name__ == "__main__":
    unittest.main()
