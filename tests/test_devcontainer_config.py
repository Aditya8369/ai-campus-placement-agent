"""
Unit tests for Dev Container / GitHub Codespaces configuration and documentation.
"""

import json
import os
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestDevContainerConfig(unittest.TestCase):
    def test_devcontainer_json_valid_and_complete(self):
        dc_path = os.path.join(REPO_ROOT, ".devcontainer", "devcontainer.json")
        self.assertTrue(os.path.exists(dc_path))
        with open(dc_path, "r", encoding="utf-8") as f:
            raw = f.read()
        cfg = json.loads(raw)

        self.assertIn("3.11", cfg.get("image", ""))
        self.assertIn(5000, cfg.get("forwardPorts", []))
        post_cmd = cfg.get("postCreateCommand", "")
        self.assertIn("requirements.txt", post_cmd)
        self.assertIn("pytest", post_cmd)

        extensions = cfg.get("customizations", {}).get("vscode", {}).get("extensions", [])
        self.assertIn("ms-python.python", extensions)
        self.assertGreaterEqual(len(extensions), 3)

        # Ensure no secrets appear in configuration
        lowered = raw.lower()
        for forbidden in ("aiza", "sk-", "gemini_api_key=", "flask_secret_key="):
            self.assertNotIn(forbidden, lowered)
        self.assertNotIn("containerEnv", cfg)
        self.assertNotIn("remoteEnv", cfg)

    def test_codespaces_doc_and_readme_link_exist(self):
        doc_path = os.path.join(REPO_ROOT, "docs", "CODESPACES_SETUP.md")
        self.assertTrue(os.path.exists(doc_path))
        with open(doc_path, "r", encoding="utf-8") as f:
            doc = f.read()
        self.assertIn("Codespaces", doc)
        self.assertIn("Secrets", doc)
        self.assertIn("5000", doc)

        with open(os.path.join(REPO_ROOT, "README.md"), "r", encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("docs/CODESPACES_SETUP.md", readme)


if __name__ == "__main__":
    unittest.main()
