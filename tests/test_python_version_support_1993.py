"""
Tests verifying Python version matrix, README support policy, per-version caching,
and runtime/lockfile consistency (#1993).
"""

from __future__ import annotations

import re
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.ci_pipeline_validator import (  # noqa: E402
    CIRuntimeValidator,
    REQUIRED_PYTHON_MAJOR,
    REQUIRED_PYTHON_MINOR,
    SUPPORTED_PYTHON_VERSIONS,
)
from utils.lockfile_validator import validate_runtime_and_lockfile  # noqa: E402


class TestPythonVersionSupport1993(unittest.TestCase):
    """Verify CI matrix, caching, README documentation, and runtime parity."""

    def test_pyproject_and_ci_workflows_define_supported_python_matrix_and_caching(self) -> None:
        pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('requires-python = ">=3.11"', pyproject_text)
        for ver in SUPPORTED_PYTHON_VERSIONS:
            self.assertIn(f"Programming Language :: Python :: {ver}", pyproject_text)

        for wf_rel in (
            ".github/workflows/ci.yml",
            ".github/workflows/python-matrix.yml",
        ):
            wf_text = (PROJECT_ROOT / wf_rel).read_text(encoding="utf-8")
            self.assertRegex(
                wf_text,
                r"actions/setup-python@(?:v5|[0-9a-f]{40})",
                f"{wf_rel} missing pinned actions/setup-python",
            )
            self.assertIn("cache: 'pip'", wf_text, f"{wf_rel} missing per-version pip cache")
            self.assertIn(
                "cache-dependency-path:",
                wf_text,
                f"{wf_rel} missing cache-dependency-path for lockfile/requirements",
            )
            for ver in SUPPORTED_PYTHON_VERSIONS:
                self.assertIn(ver, wf_text, f"{wf_rel} missing Python {ver} in matrix")
            self.assertIn("excluded", wf_text.lower(), f"{wf_rel} should document excluded versions")

    def test_readme_documents_supported_and_excluded_python_versions(self) -> None:
        readme_text = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Supported Python Versions", readme_text)
        self.assertIn("Python 3.11", readme_text)
        self.assertIn("Python 3.12", readme_text)
        self.assertIn("Excluded", readme_text)
        self.assertIn("3.10", readme_text)
        self.assertIn("3.13", readme_text)
        self.assertIn("requires-python", readme_text)

    def test_runtime_pin_and_lockfile_consistent(self) -> None:
        ok, errors = validate_runtime_and_lockfile()
        self.assertTrue(ok, f"Runtime pin / lockfile mismatch: {errors}")

    def test_ci_runtime_validator_enforces_python_311_minimum(self) -> None:
        self.assertEqual((REQUIRED_PYTHON_MAJOR, REQUIRED_PYTHON_MINOR), (3, 11))
        res_pass = CIRuntimeValidator.check_python_version()
        self.assertEqual(res_pass["required_minimum"], "3.11")
        self.assertTrue(res_pass["supported"])
        self.assertEqual(res_pass["status"], "PASS")

        fake_old = types.SimpleNamespace(major=3, minor=10, micro=14)
        with patch.object(sys, "version_info", fake_old):
            res_old = CIRuntimeValidator.check_python_version()
        self.assertFalse(res_old["supported"])
        self.assertEqual(res_old["status"], "FAIL")

    def test_github_workflows_have_valid_indentation_and_keys(self) -> None:
        for wf_rel in (".github/workflows/ci.yml", ".github/workflows/python-matrix.yml"):
            text = (PROJECT_ROOT / wf_rel).read_text(encoding="utf-8")
            self.assertNotIn("\t", text, f"Tab character found in {wf_rel}")
            self.assertRegex(text, re.compile(r"^\s*python-version:\s*\[", re.MULTILINE))


if __name__ == "__main__":
    unittest.main()
