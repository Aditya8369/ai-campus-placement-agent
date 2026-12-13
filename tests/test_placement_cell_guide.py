from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent


class PlacementCellGuideTests(unittest.TestCase):
    def test_guide_exists_and_covers_deployment_ai_providers_and_maintenance(self):
        guide_path = REPO_ROOT / "docs" / "PLACEMENT_CELL_GUIDE.md"
        self.assertTrue(guide_path.is_file())
        content = guide_path.read_text(encoding="utf-8")

        for required in (
            "GEMINI_API_KEY",
            "AI_PROVIDER",
            "ollama",
            "data/companies.json",
            "Backups",
            "Student Privacy",
            "ENABLE_PII_REDACTION",
        ):
            self.assertIn(required, content)

    def test_every_top_level_data_file_is_listed_in_guide(self):
        guide_text = (REPO_ROOT / "docs" / "PLACEMENT_CELL_GUIDE.md").read_text(encoding="utf-8")
        data_dir = REPO_ROOT / "data"
        for json_file in sorted(data_dir.glob("*.json")):
            rel_path = f"data/{json_file.name}"
            self.assertIn(rel_path, guide_text, f"{rel_path} is missing from PLACEMENT_CELL_GUIDE.md")

    def test_readme_links_to_placement_cell_guide(self):
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(docs/PLACEMENT_CELL_GUIDE.md)", readme)


if __name__ == "__main__":
    unittest.main()
