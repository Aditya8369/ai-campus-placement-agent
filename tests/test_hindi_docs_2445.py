import re
import textwrap
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FENCED_BLOCK_RE = re.compile(r"```[a-zA-Z0-9_-]*\n(.*?)```", re.DOTALL)
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _normalize_block(block: str) -> str:
    return "\n".join(line.strip() for line in textwrap.dedent(block).strip().splitlines())


class TestHindiDocsTranslation2445(unittest.TestCase):
    def _read(self, name: str) -> str:
        path = REPO_ROOT / name
        self.assertTrue(path.exists(), f"{name} must exist at repository root")
        return path.read_text(encoding="utf-8")

    def test_hindi_docs_exist_and_use_devanagari(self):
        readme_hi = self._read("README.hi.md")
        contrib_hi = self._read("CONTRIBUTING.hi.md")
        self.assertRegex(readme_hi, DEVANAGARI_RE)
        self.assertRegex(contrib_hi, DEVANAGARI_RE)

    def test_top_language_links_cross_reference_english_and_hindi(self):
        readme_en_top = "\n".join(self._read("README.md").splitlines()[:10])
        readme_hi_top = "\n".join(self._read("README.hi.md").splitlines()[:10])
        contrib_en_top = "\n".join(self._read("CONTRIBUTING.md").splitlines()[:10])
        contrib_hi_top = "\n".join(self._read("CONTRIBUTING.hi.md").splitlines()[:10])

        self.assertIn("(README.hi.md)", readme_en_top)
        self.assertIn("(README.md)", readme_hi_top)
        self.assertIn("(CONTRIBUTING.hi.md)", readme_hi_top)

        self.assertIn("(CONTRIBUTING.hi.md)", contrib_en_top)
        self.assertIn("(CONTRIBUTING.md)", contrib_hi_top)
        self.assertIn("(README.hi.md)", contrib_hi_top)

    def test_commands_and_code_blocks_stay_in_english_and_unchanged(self):
        for en_name, hi_name in (
            ("README.md", "README.hi.md"),
            ("CONTRIBUTING.md", "CONTRIBUTING.hi.md"),
        ):
            en_text = self._read(en_name)
            hi_text = self._read(hi_name)
            en_blocks = {_normalize_block(b) for b in FENCED_BLOCK_RE.findall(en_text)}
            hi_blocks = [_normalize_block(b) for b in FENCED_BLOCK_RE.findall(hi_text)]
            self.assertGreater(len(hi_blocks), 5, f"Expected code blocks in {hi_name}")
            for block in hi_blocks:
                self.assertIsNone(
                    DEVANAGARI_RE.search(block),
                    f"Code/command block in {hi_name} must remain in English:\n{block[:120]}",
                )
                self.assertIn(
                    block,
                    en_blocks,
                    f"Code/command block in {hi_name} altered relative to {en_name}:\n{block[:120]}",
                )

    def test_translation_sync_and_hindi_reviewer_notes_present(self):
        for rel in ("README.md", "CONTRIBUTING.md"):
            text = self._read(rel).lower()
            self.assertIn("keeping translations in sync", text)
            self.assertIn("hindi speaker", text)

        for rel in ("README.hi.md", "CONTRIBUTING.hi.md"):
            text = self._read(rel)
            self.assertIn("Keeping Translations in Sync", text)
            self.assertIn("हिन्दी भाषी", text)

    def test_relative_file_links_in_hindi_docs_resolve(self):
        for rel in ("README.hi.md", "CONTRIBUTING.hi.md"):
            text = self._read(rel)
            for target in MD_LINK_RE.findall(text):
                clean = target.split("#", 1)[0].strip()
                if (
                    not clean
                    or clean.startswith(("http://", "https://", "mailto:", "/"))
                ):
                    continue
                target_path = REPO_ROOT / clean
                self.assertTrue(
                    target_path.exists(),
                    f"Broken relative link {clean!r} in {rel}",
                )


if __name__ == "__main__":
    unittest.main()
