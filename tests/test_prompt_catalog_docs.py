"""
Tests verifying docs/PROMPT_CATALOG.md stays in sync with prompts/*.txt
and is linked from CONTRIBUTING.md.
"""

import os
import unittest

from utils.prompt_loader import load_prompt

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestPromptCatalogDocs(unittest.TestCase):
    def test_every_prompt_file_is_documented_with_matching_inputs_and_version(self):
        catalog_path = os.path.join(REPO_ROOT, "docs", "PROMPT_CATALOG.md")
        self.assertTrue(os.path.exists(catalog_path))
        with open(catalog_path, "r", encoding="utf-8") as f:
            catalog = f.read()

        prompts_dir = os.path.join(REPO_ROOT, "prompts")
        prompt_files = sorted(fn[:-4] for fn in os.listdir(prompts_dir) if fn.endswith(".txt"))
        self.assertGreaterEqual(len(prompt_files), 20)

        for name in prompt_files:
            pt = load_prompt(name)
            self.assertIn(f"### `{name}`", catalog, f"Missing heading for prompt '{name}'")
            self.assertIn(f"`{pt.version}`", catalog, f"Missing version '{pt.version}' for '{name}'")
            for placeholder in pt.required_placeholders:
                self.assertIn(
                    f"`{placeholder}`",
                    catalog,
                    f"Missing input placeholder '{placeholder}' for '{name}'",
                )

    def test_catalog_documents_rules_and_new_prompt_template(self):
        with open(os.path.join(REPO_ROOT, "docs", "PROMPT_CATALOG.md"), "r", encoding="utf-8") as f:
            catalog = f.read()
        self.assertIn("Rules for Changing an Existing Prompt", catalog)
        self.assertIn("Bump the Version", catalog)
        self.assertIn("Run Regression Tests", catalog)
        self.assertIn("Template for Documenting New Prompts", catalog)
        self.assertIn("Known Failure Modes", catalog)

    def test_contributing_links_to_prompt_catalog(self):
        with open(os.path.join(REPO_ROOT, "CONTRIBUTING.md"), "r", encoding="utf-8") as f:
            contrib = f.read()
        self.assertIn("docs/PROMPT_CATALOG.md", contrib)


if __name__ == "__main__":
    unittest.main()
