"""Tests for Issue #2228: Semantic Versioning, Health/Footer Version Exposure & Release Workflow."""

import importlib.util
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

from utils.version import (
    get_app_version,
    get_version_info,
    is_prerelease_tag,
    is_valid_version_tag,
    normalize_version,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
_HAS_FLASK = importlib.util.find_spec("flask") is not None


class TestSemverReleaseWorkflow2228(unittest.TestCase):
    def test_valid_and_invalid_semver_tags(self):
        for valid in ("v1.0.0", "v0.1.0", "v2.14.3", "v1.2.0-rc.1", "v1.0.0+build.5"):
            self.assertTrue(is_valid_version_tag(valid), f"Expected valid SemVer tag: {valid}")

        for invalid in ("1.0.0", "v1", "v1.2", "v01.0.0", "v1.0.0.1", "latest", "verify", "nightly-build", ""):
            self.assertFalse(is_valid_version_tag(invalid), f"Expected non-version tag rejected: {invalid}")

        self.assertFalse(is_prerelease_tag("v1.0.0"))
        self.assertTrue(is_prerelease_tag("v1.2.0-rc.1"))
        self.assertEqual(normalize_version("v2.3.4"), "2.3.4")
        self.assertEqual(normalize_version("ai-campus-placement-agent@1.5.0"), "1.5.0")

    def test_get_app_version_reads_pyproject_and_respects_env_override(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("APP_VERSION", None)
            ver = get_app_version()
            self.assertRegex(ver, r"^\d+\.\d+\.\d+")
            info = get_version_info()
            self.assertEqual(info["version"], ver)
            self.assertTrue(info["tag"].startswith("v"))
            self.assertTrue(info["is_semver"])

        with tempfile.TemporaryDirectory() as tmpdir:
            pyproj = Path(tmpdir) / "pyproject.toml"
            pyproj.write_text('[project]\nname = "demo"\nversion = "3.4.5"\n', encoding="utf-8")
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("APP_VERSION", None)
                self.assertEqual(get_app_version(pyproject_path=pyproj), "3.4.5")

        with patch.dict(os.environ, {"APP_VERSION": "v2.9.1"}, clear=False):
            self.assertEqual(get_app_version(), "2.9.1")

    def test_app_exposes_version_in_health_routes_context_and_footers(self):
        api_py = (REPO_ROOT / "routes" / "api.py").read_text(encoding="utf-8")
        self.assertIn('"version": get_app_version()', api_py)

        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn('"app_version": get_app_version()', routes_init)

        for tmpl_rel in ("templates/base.html", "templates/index.html"):
            html = (REPO_ROOT / tmpl_rel).read_text(encoding="utf-8")
            self.assertIn('id="appVersionBadge"', html, f"Missing footer version badge in {tmpl_rel}")
            self.assertIn("app_version", html, f"Missing app_version template var in {tmpl_rel}")

        env_ex = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("APP_VERSION=", env_ex)

    def test_release_workflow_creates_release_only_for_valid_semver_tags(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "release.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/release.yml")
        wf_text = wf_path.read_text(encoding="utf-8")
        parsed = yaml.safe_load(wf_text)

        on_cfg = parsed.get("on") if "on" in parsed else parsed.get(True, {})
        self.assertIn("tags", on_cfg["push"])
        self.assertEqual(parsed.get("permissions"), {"contents": "read"})

        jobs = parsed["jobs"]
        self.assertIn("validate-tag", jobs)
        self.assertIn("create-release", jobs)
        self.assertEqual(
            jobs["create-release"].get("if"),
            "needs.validate-tag.outputs.is_valid_semver == 'true'",
        )
        self.assertEqual(jobs["create-release"].get("permissions"), {"contents": "write"})
        self.assertIn("is_valid_version_tag", wf_text)
        self.assertIn("gh release create", wf_text)
        self.assertIn("--generate-notes", wf_text)

        uses_matches = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", wf_text, re.MULTILINE)
        self.assertGreaterEqual(len(uses_matches), 3)
        for ref in uses_matches:
            self.assertRegex(ref, r"^[^@]+@[0-9a-f]{40}$", f"Action must be SHA-pinned: {ref}")

    def test_contributing_and_changelog_document_semver_release_steps(self):
        contrib = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("Release Process & Semantic Versioning", contrib)
        self.assertIn("vX.Y.Z", contrib)
        self.assertIn("git tag -a", contrib)
        self.assertIn("Non-version tags", contrib)
        self.assertIn(".github/workflows/release.yml", contrib)

        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("#2228", changelog)

    @unittest.skipUnless(_HAS_FLASK, "Flask is required for live endpoint test")
    def test_health_endpoint_returns_version_when_flask_available(self):
        from app import create_app

        app = create_app()
        app.config["TESTING"] = True
        client = app.test_client()
        resp = client.get("/healthz")
        payload = resp.get_json()
        self.assertIn("version", payload)
        self.assertEqual(payload["version"], get_app_version())


if __name__ == "__main__":
    unittest.main()
