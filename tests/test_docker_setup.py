import re
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
DOCKERFILE = ROOT_DIR / "Dockerfile"
DOCKERIGNORE = ROOT_DIR / ".dockerignore"
DEPLOYMENT_GUIDE = ROOT_DIR / "docs" / "DEPLOYMENT_GUIDE.md"


class TestDockerSetup(unittest.TestCase):
    def test_dockerfile_uses_slim_base_non_root_and_healthcheck(self):
        content = DOCKERFILE.read_text(encoding="utf-8")

        # Small base image
        self.assertIn("FROM python:3.11-slim", content)
        # Non-root user created and activated
        self.assertRegex(content, r"useradd\s+.*appuser")
        self.assertRegex(content, r"(?m)^USER\s+appuser\s*$")
        # Healthcheck targets /healthz
        self.assertIn("HEALTHCHECK", content)
        self.assertIn("/healthz", content)
        # Binds to 0.0.0.0 and supports PORT
        self.assertIn("0.0.0.0", content)
        self.assertIn("PORT", content)

        # No secrets baked into Dockerfile
        self.assertNotIn("AIza", content)
        self.assertNotRegex(content, r"(?im)^ENV\s+.*GEMINI_API_KEY\s*=")
        self.assertNotRegex(content, r"(?im)^ENV\s+.*FLASK_SECRET_KEY\s*=")
        self.assertNotRegex(content, r"(?im)^COPY\s+\.env\b")

    def test_dockerignore_excludes_secrets_and_local_state(self):
        lines = {
            line.strip()
            for line in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        for required_entry in (".git", ".env", ".env.*", "*.pem", "*.key", "*.db", "*.sqlite", "tests"):
            self.assertIn(required_entry, lines, f".dockerignore missing '{required_entry}'")

    def test_deployment_guide_covers_docker_run_and_free_hosting(self):
        guide = DEPLOYMENT_GUIDE.read_text(encoding="utf-8")
        self.assertIn("docker build", guide)
        self.assertIn("docker run", guide)
        self.assertIn("/healthz", guide)
        self.assertIn("Render", guide)
        self.assertIn("GEMINI_API_KEY", guide)


if __name__ == "__main__":
    unittest.main()
