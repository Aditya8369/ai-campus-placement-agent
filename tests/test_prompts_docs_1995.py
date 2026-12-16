"""
Tests for centralized prompt documentation in docs/prompts.md (#1995).

Verifies:
1. Every template file in prompts/*.txt is documented in docs/prompts.md with
   Purpose, Input Variables, Output Format, Known Limitations, and source links.
2. Safe-change rules and concrete test commands are documented.
3. Every relative file link inside docs/prompts.md resolves to an existing
   file or directory in the repository.
4. CONTRIBUTING.md references docs/prompts.md.
"""

import os
import re
import unittest
from pathlib import Path

from utils.prompt_loader import load_prompt

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_PROMPTS_PATH = REPO_ROOT / "docs" / "prompts.md"
CONTRIBUTING_PATH = REPO_ROOT / "CONTRIBUTING.md"
PROMPTS_DIR = REPO_ROOT / "prompts"


class TestPromptsDocs(unittest.TestCase):
    def setUp(self):
        self.assertTrue(DOCS_PROMPTS_PATH.exists(), "docs/prompts.md must exist")
        self.content = DOCS_PROMPTS_PATH.read_text(encoding="utf-8")

    def test_every_prompt_template_documented_with_required_metadata(self):
        prompt_names = sorted(p.stem for p in PROMPTS_DIR.glob("*.txt"))
        self.assertGreaterEqual(len(prompt_names), 20)

        sections = re.split(r"^### `([^`]+)`\s*$", self.content, flags=re.MULTILINE)
        section_map = {}
        for idx in range(1, len(sections), 2):
            name = sections[idx].strip()
            body = sections[idx + 1]
            section_map[name] = body

        for name in prompt_names:
            self.assertIn(name, section_map, f"docs/prompts.md missing section for '{name}'")
            section_body = section_map[name]
            pt = load_prompt(name)

            self.assertIn("**Purpose:**", section_body, f"'{name}' missing Purpose field")
            self.assertIn("**Input Variables:**", section_body, f"'{name}' missing Input Variables field")
            self.assertIn("**Output Format:**", section_body, f"'{name}' missing Output Format field")
            self.assertIn("**Known Limitations:**", section_body, f"'{name}' missing Known Limitations field")
            self.assertIn(f"../prompts/{name}.txt", section_body, f"'{name}' missing link to prompts/{name}.txt")
            self.assertIn(pt.version, section_body, f"'{name}' missing version {pt.version}")

            for placeholder in pt.required_placeholders:
                self.assertIn(
                    f"`{placeholder}`",
                    section_body,
                    f"'{name}' missing input placeholder `{placeholder}`",
                )

    def test_safe_modification_guidance_and_test_commands_present(self):
        self.assertIn("How to Change a Prompt Safely", self.content)
        self.assertIn("Which Tests to Run", self.content)
        self.assertIn("tests/test_prompt_templates.py", self.content)
        self.assertIn("tests/test_prompt_evaluation.py", self.content)
        self.assertIn("tests/test_prompt_injection_hardening.py", self.content)
        self.assertIn("tests/test_prompts_docs_1995.py", self.content)

    def test_all_relative_links_resolve_to_existing_repo_paths(self):
        # Ignore anchors (#...) and external URLs
        links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", self.content)
        self.assertGreater(len(links), 10)
        for target in links:
            if target.startswith(("http://", "https://", "#")):
                continue
            path_only = target.split("#", 1)[0]
            resolved = (DOCS_PROMPTS_PATH.parent / path_only).resolve()
            self.assertTrue(
                resolved.exists(),
                f"Broken relative link in docs/prompts.md: '{target}' -> {resolved}",
            )

    def test_contributing_references_docs_prompts(self):
        self.assertTrue(CONTRIBUTING_PATH.exists())
        contrib = CONTRIBUTING_PATH.read_text(encoding="utf-8")
        self.assertIn("docs/prompts.md", contrib)


if __name__ == "__main__":
    unittest.main()
