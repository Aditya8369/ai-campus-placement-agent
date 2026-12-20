"""
Contract tests for Client-Side JavaScript Test Runner & Split Modules (#2321).
===========================================================================
Verifies:
- Vitest + jsdom configuration in `package.json` and `vitest.config.mjs`.
- Single-command `npm test` / `make test-js` and CI `js-unit-tests` job wiring.
- Pure extracted utility modules (`grade_logic.js`, `screening_timer.js`,
  `ctc_formatters.js`, `application_filters.js`) stay DOM-free while DOM wrapper
  scripts and templates load them cleanly as ES modules.
- Runs `npm test` live when Node & local Vitest are present in the environment.
"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
HAS_LOCAL_VITEST = bool(shutil.which("npm")) and (REPO_ROOT / "node_modules" / ".bin" / "vitest").exists()


class TestClientSideJsSuite2321(unittest.TestCase):
    """Validates Vitest/jsdom setup, module separation, and CI execution wiring."""

    def test_package_json_and_vitest_config(self) -> None:
        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        scripts = pkg.get("scripts") or {}
        dev_deps = pkg.get("devDependencies") or {}

        self.assertEqual(scripts.get("test"), "vitest run")
        self.assertIn("vitest", dev_deps)
        self.assertIn("jsdom", dev_deps)

        vitest_cfg = (REPO_ROOT / "vitest.config.mjs").read_text(encoding="utf-8")
        self.assertIn('environment: "jsdom"', vitest_cfg)
        self.assertIn("tests/js/unit/", vitest_cfg)

    def test_split_pure_logic_modules_have_zero_dom_coupling(self) -> None:
        pure_modules = (
            "static/js/modules/grade_logic.js",
            "static/js/modules/screening_timer.js",
            "static/js/modules/ctc_formatters.js",
            "static/js/modules/application_filters.js",
        )
        for rel_path in pure_modules:
            src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
            self.assertIn("export ", src, f"{rel_path} must export pure functions")
            for forbidden in ("document.", "window.", "localStorage", "sessionStorage"):
                self.assertNotIn(
                    forbidden,
                    src,
                    f"Pure module {rel_path} must remain free of DOM global {forbidden!r}",
                )

        wrapper_pairs = (
            ("static/js/grade_converter.js", "./modules/grade_logic.js"),
            ("static/js/phone_screening.js", "./modules/screening_timer.js"),
            ("static/js/ctc_calculator.js", "./modules/ctc_formatters.js"),
            ("static/js/applications.js", "./modules/application_filters.js"),
        )
        for wrapper_path, imported in wrapper_pairs:
            src = (REPO_ROOT / wrapper_path).read_text(encoding="utf-8")
            self.assertIn(imported, src, f"{wrapper_path} must import {imported}")

        profile_html = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
        self.assertIn('type="module" src="{{ url_for(\'static\', filename=\'js/grade_converter.js\') }}"', profile_html)
        phone_html = (REPO_ROOT / "templates" / "phone_screening.html").read_text(encoding="utf-8")
        self.assertIn('type="module" src="{{ url_for(\'static\', filename=\'js/phone_screening.js\') }}"', phone_html)

    def test_unit_test_files_and_ci_job_present(self) -> None:
        unit_tests = list((REPO_ROOT / "tests" / "js" / "unit").glob("*.test.mjs"))
        self.assertGreaterEqual(len(unit_tests), 5)
        for tf in unit_tests:
            content = tf.read_text(encoding="utf-8")
            self.assertIn('from "vitest"', content, f"{tf.name} should use Vitest runner")

        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("js-unit-tests:", ci_yml)
        self.assertIn("npm test", ci_yml)
        self.assertIn("actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020", ci_yml)

    @unittest.skipUnless(HAS_LOCAL_VITEST, "Node/Vitest binary is not installed in local environment")
    def test_vitest_suite_passes_via_npm_test(self) -> None:
        proc = subprocess.run(
            ["npm", "test"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"npm test failed:\n{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
