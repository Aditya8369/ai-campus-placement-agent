"""Tests for Issue #2231: Offline CycloneDX SBOM Generation & Release Workflow."""

import hashlib
import json
import re
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.generate_sbom import (
    CYCLONEDX_SCHEMA_URI,
    CYCLONEDX_SPEC_VERSION,
    DEV_TOOL_PACKAGES,
    generate_cyclonedx_sbom,
    main as sbom_cli_main,
    validate_cyclonedx_sbom,
)
from utils.lockfile_validator import parse_lockfile

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestReleaseSbom2231(unittest.TestCase):
    def test_generates_valid_cyclonedx_sbom_completely_offline(self):
        with patch.object(socket, "create_connection", side_effect=AssertionError("Network access prohibited")):
            bom = generate_cyclonedx_sbom(release_version="v1.4.0", deterministic=True)

        self.assertEqual(bom["$schema"], CYCLONEDX_SCHEMA_URI)
        self.assertEqual(bom["bomFormat"], "CycloneDX")
        self.assertEqual(bom["specVersion"], CYCLONEDX_SPEC_VERSION)
        self.assertEqual(bom["metadata"]["component"]["version"], "1.4.0")
        self.assertTrue(bom["serialNumber"].startswith("urn:uuid:"))

        errors = validate_cyclonedx_sbom(bom)
        self.assertEqual(errors, [])

        locked = parse_lockfile(REPO_ROOT / "requirements-lock.txt")
        expected_runtime = {k: v for k, v in locked.items() if k not in DEV_TOOL_PACKAGES}
        by_name = {c["name"].lower(): c for c in bom["components"]}

        self.assertEqual(len(bom["components"]), len(expected_runtime))
        for norm_key, entry in expected_runtime.items():
            pkg_lower = str(entry["name"]).lower()
            self.assertIn(pkg_lower, by_name)
            comp = by_name[pkg_lower]
            self.assertEqual(comp["version"], entry["version"])
            self.assertEqual(comp["scope"], "required")
            self.assertTrue(comp["purl"].startswith("pkg:pypi/"))
            self.assertTrue(comp.get("hashes"), f"Missing SHA-256 hashes for {entry['name']}")

        for dev_pkg in ("pytest", "hypothesis", "flake8", "black"):
            self.assertNotIn(dev_pkg, by_name)

    def test_include_dev_adds_dev_tools_with_optional_scope(self):
        bom_with_dev = generate_cyclonedx_sbom(include_dev=True)
        self.assertEqual(validate_cyclonedx_sbom(bom_with_dev, include_dev=True), [])
        by_name = {c["name"].lower(): c for c in bom_with_dev["components"]}
        for dev_pkg in ("pytest", "hypothesis", "flake8", "black"):
            self.assertIn(dev_pkg, by_name)
            self.assertEqual(by_name[dev_pkg]["scope"], "optional")

    def test_validation_detects_missing_or_mismatched_pinned_dependency(self):
        bom = generate_cyclonedx_sbom()
        broken = json.loads(json.dumps(bom))
        broken["components"][0]["version"] = "0.0.0-invalid"
        errors = validate_cyclonedx_sbom(broken)
        self.assertTrue(any("Version mismatch" in err for err in errors))

        dropped = json.loads(json.dumps(bom))
        dropped["components"].pop(0)
        errors_missing = validate_cyclonedx_sbom(dropped)
        self.assertTrue(any("Missing pinned dependency" in err for err in errors_missing))

    def test_cli_writes_validated_sbom_and_matching_sha256(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "sbom.cdx.json"
            exit_code = sbom_cli_main(
                ["--output", str(out_path), "--release-version", "v2.0.0", "--validate", "--deterministic"]
            )
            self.assertEqual(exit_code, 0)
            self.assertTrue(out_path.is_file())
            sha_path = out_path.with_name("sbom.cdx.json.sha256")
            self.assertTrue(sha_path.is_file())

            raw_bytes = out_path.read_bytes()
            expected_digest = hashlib.sha256(raw_bytes).hexdigest()
            self.assertEqual(sha_path.read_text(encoding="utf-8").strip(), f"{expected_digest}  sbom.cdx.json")

            parsed = json.loads(raw_bytes.decode("utf-8"))
            self.assertEqual(parsed["metadata"]["component"]["version"], "2.0.0")

    def test_workflow_and_documentation_cover_release_manual_and_usage(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "release-sbom.yml"
        self.assertTrue(wf_path.is_file(), "Missing .github/workflows/release-sbom.yml")
        wf_text = wf_path.read_text(encoding="utf-8")

        self.assertIn("release:", wf_text)
        self.assertIn("workflow_dispatch:", wf_text)
        self.assertIn("permissions:", wf_text)
        self.assertIn("contents: read", wf_text)
        self.assertIn("contents: write", wf_text)
        self.assertIn("scripts/generate_sbom.py", wf_text)
        self.assertIn("gh release upload", wf_text)
        self.assertIn("cyclonedx-sbom", wf_text)

        # Ensure every GitHub Action in release-sbom.yml is pinned to a 40-char commit SHA
        uses_matches = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", wf_text, re.MULTILINE)
        self.assertGreaterEqual(len(uses_matches), 3)
        for action_ref in uses_matches:
            self.assertRegex(
                action_ref,
                r"^[^@]+@[0-9a-f]{40}$",
                f"Action must be pinned to a full commit SHA: {action_ref}",
            )

        sbom_doc = (REPO_ROOT / "docs" / "SBOM.md").read_text(encoding="utf-8")
        self.assertIn("CycloneDX", sbom_doc)
        self.assertIn("scripts/generate_sbom.py", sbom_doc)
        self.assertIn("sha256sum", sbom_doc)
        self.assertIn("gh release download", sbom_doc)

        sec_doc = (REPO_ROOT / "docs" / "DEPENDENCY_SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("SBOM.md", sec_doc)


if __name__ == "__main__":
    unittest.main()
