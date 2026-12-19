"""Tests for Issue #2230: Container Image Build, Trivy Scan & Ignore Policy."""

import json
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

import yaml

from scripts.validate_trivy_ignore import (
    main as trivy_validator_cli,
    render_trivy_ignorefile,
    summarize_trivy_json,
    validate_trivy_ignore_file,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestContainerTrivyScan2230(unittest.TestCase):
    def test_committed_trivy_ignore_yaml_is_valid(self):
        entries, errors = validate_trivy_ignore_file(REPO_ROOT / ".trivyignore.yaml")
        self.assertEqual(errors, [])
        self.assertIsInstance(entries, list)

    def test_ignore_validator_accepts_justified_entries_and_renders_ignorefile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            ignore_yaml = tmp / ".trivyignore.yaml"
            ignore_yaml.write_text(
                """
ignored_vulnerabilities:
  - id: "CVE-2026-12345"
    package: "openssl"
    reason: "Affected TLS renegotiation path is disabled in WSGI frontend config."
    expiry: "2027-02-01"
""".strip()
                + "\n",
                encoding="utf-8",
            )
            entries, errors = validate_trivy_ignore_file(ignore_yaml, today=date(2026, 12, 19))
            self.assertEqual(errors, [])
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["id"], "CVE-2026-12345")

            rendered_path = tmp / ".trivyignore"
            render_trivy_ignorefile(entries, rendered_path)
            rendered = rendered_path.read_text(encoding="utf-8")
            self.assertIn("package=openssl", rendered)
            self.assertIn("CVE-2026-12345 exp:2027-02-01", rendered)

    def test_ignore_validator_rejects_expired_placeholder_and_malformed_entries(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ignore_yaml = Path(tmpdir) / ".trivyignore.yaml"
            ignore_yaml.write_text(
                """
ignored_vulnerabilities:
  - id: "NOT-A-CVE"
    package: ""
    reason: "todo"
    expiry: "2026-01-01"
  - id: "CVE-2026-99999"
    package: "zlib1g"
    reason: "Too far into the future without scheduled review cycle."
    expiry: "2030-01-01"
""".strip()
                + "\n",
                encoding="utf-8",
            )
            _, errors = validate_trivy_ignore_file(ignore_yaml, today=date(2026, 12, 19))
            combined = "\n".join(errors)
            self.assertIn("invalid or missing vulnerability ID", combined)
            self.assertIn("package: affected package name is required", combined)
            self.assertIn("detailed justification", combined)
            self.assertIn("expired on 2026-01-01", combined)
            self.assertIn("exceeds 180-day limit", combined)

    def test_trivy_json_report_summarization_and_cli(self):
        sample_report = {
            "ArtifactName": "ai-campus-placement-agent:latest",
            "Results": [
                {
                    "Target": "ai-campus-placement-agent:latest (debian 12)",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-4242",
                            "PkgName": "libssl3",
                            "InstalledVersion": "3.0.11",
                            "FixedVersion": "3.0.15",
                            "Severity": "CRITICAL",
                            "Title": "OpenSSL buffer overflow",
                        },
                        {
                            "VulnerabilityID": "CVE-2026-4243",
                            "PkgName": "curl",
                            "InstalledVersion": "7.88.1",
                            "FixedVersion": "",
                            "Severity": "HIGH",
                            "Title": "HTTP header injection",
                        },
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            rep_path = tmp / "report.json"
            sum_path = tmp / "summary.md"
            rep_path.write_text(json.dumps(sample_report), encoding="utf-8")

            summary = summarize_trivy_json(rep_path)
            self.assertEqual(summary["counts"]["CRITICAL"], 1)
            self.assertEqual(summary["counts"]["HIGH"], 1)
            self.assertEqual(summary["high_critical_count"], 2)
            self.assertIn("CVE-2026-4242", summary["markdown"])
            self.assertIn("libssl3", summary["markdown"])

            rc = trivy_validator_cli(
                [
                    "--ignore-yaml",
                    str(REPO_ROOT / ".trivyignore.yaml"),
                    "--render-ignorefile",
                    str(tmp / "trivyignore"),
                    "--summarize-report",
                    str(rep_path),
                    "--summary-out",
                    str(sum_path),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(sum_path.is_file())
            self.assertIn("CVE-2026-4242", sum_path.read_text(encoding="utf-8"))

    def test_docker_workflow_builds_scans_high_critical_and_uploads_artifact(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "docker.yml"
        wf_text = wf_path.read_text(encoding="utf-8")
        parsed = yaml.safe_load(wf_text)

        self.assertEqual(parsed.get("permissions"), {"contents": "read"})
        docker_job = parsed["jobs"]["docker"]
        self.assertLessEqual(int(docker_job["timeout-minutes"]), 20)

        self.assertIn("load: true", wf_text)
        self.assertIn("--severity HIGH,CRITICAL", wf_text)
        self.assertIn("--exit-code 1", wf_text)
        self.assertIn("--ignorefile /tmp/trivyignore", wf_text)
        self.assertIn("trivy-container-report", wf_text)
        self.assertIn("if: always()", wf_text)

        uses_matches = re.findall(r"^\s*-?\s*uses:\s*([^\s#]+)", wf_text, re.MULTILINE)
        self.assertGreaterEqual(len(uses_matches), 4)
        for ref in uses_matches:
            self.assertRegex(ref, r"^[^@]+@[0-9a-f]{40}$", f"Expected SHA-pinned action: {ref}")

        sec_doc = (REPO_ROOT / "docs" / "DEPENDENCY_SECURITY.md").read_text(encoding="utf-8")
        self.assertIn(".trivyignore.yaml", sec_doc)
        self.assertIn("trivy-container-report", sec_doc)


if __name__ == "__main__":
    unittest.main()
