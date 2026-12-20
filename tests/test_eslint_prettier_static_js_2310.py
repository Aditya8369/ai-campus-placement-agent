"""Contract and static hygiene tests for ESLint & Prettier setup (#2310)."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import unittest
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
HAS_LOCAL_ESLINT = bool(shutil.which("npm")) and (
    REPO_ROOT / "node_modules" / ".bin" / "eslint"
).exists()
HAS_LOCAL_PRETTIER = bool(shutil.which("npm")) and (
    REPO_ROOT / "node_modules" / ".bin" / "prettier"
).exists()


class TestEslintPrettierStaticJs2310(unittest.TestCase):
    """Validates ESLint/Prettier config, CI changed-files job, docs, and JS hygiene."""

    def test_eslint_and_prettier_configs_present(self) -> None:
        eslint_cfg = (REPO_ROOT / "eslint.config.mjs").read_text(encoding="utf-8")
        self.assertIn("eslint-config-prettier", eslint_cfg)
        self.assertIn("static/js/vercel-analytics.js", eslint_cfg)
        self.assertIn("static/js/modules/**/*.js", eslint_cfg)
        self.assertIn("static/js/*.js", eslint_cfg)
        self.assertIn('"no-unused-vars"', eslint_cfg)
        self.assertIn('"no-debugger"', eslint_cfg)
        self.assertIn("eqeqeq", eslint_cfg)

        prettier_cfg = json.loads(
            (REPO_ROOT / ".prettierrc.json").read_text(encoding="utf-8")
        )
        self.assertTrue(prettier_cfg.get("semi"))
        self.assertFalse(prettier_cfg.get("singleQuote"))
        self.assertEqual(prettier_cfg.get("tabWidth"), 2)
        self.assertEqual(prettier_cfg.get("endOfLine"), "lf")

        prettier_ignore = (REPO_ROOT / ".prettierignore").read_text(encoding="utf-8")
        self.assertIn("#", prettier_ignore)
        self.assertIn("static/js/vercel-analytics.js", prettier_ignore)

    def test_package_json_scripts_and_dev_dependencies(self) -> None:
        pkg = json.loads((REPO_ROOT / "package.json").read_text(encoding="utf-8"))
        scripts = pkg.get("scripts") or {}
        dev_deps = pkg.get("devDependencies") or {}

        for script_key in ("lint:js", "format:js", "format:js:check"):
            self.assertIn(script_key, scripts)
            self.assertIn("static/js", scripts[script_key])

        for dep in ("eslint", "@eslint/js", "eslint-config-prettier", "globals", "prettier"):
            self.assertIn(dep, dev_deps)

    def test_ci_workflow_runs_checks_on_changed_files_and_valid_yaml(self) -> None:
        ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
        ci_text = ci_path.read_text(encoding="utf-8")
        parsed = yaml.safe_load(ci_text)
        self.assertIsInstance(parsed, dict)
        self.assertIn("js-lint-and-format", parsed.get("jobs", {}))

        self.assertIn("git diff --name-only", ci_text)
        self.assertIn("npx eslint --no-warn-ignored", ci_text)
        self.assertIn("npx prettier --check", ci_text)
        self.assertIn("npm run lint:js", ci_text)
        self.assertIn("npm run format:js:check", ci_text)

    def test_contributing_documents_local_eslint_and_prettier_commands(self) -> None:
        contributing = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for expected in (
            "npm install",
            "npm run lint:js",
            "npm run format:js:check",
            "npm run format:js",
            "npx eslint",
            "npx prettier --check",
            "eslint.config.mjs",
            ".prettierrc.json",
        ):
            self.assertIn(expected, contributing)

    def test_static_js_has_no_unused_es_imports_or_broken_exports(self) -> None:
        from utils.js_lint_checks import check_js_hygiene

        js_files = [
            f
            for f in sorted((REPO_ROOT / "static" / "js").rglob("*.js"))
            if f.name != "vercel-analytics.js"
        ]
        self.assertGreater(len(js_files), 50)

        for file_path in js_files:
            rel = file_path.relative_to(REPO_ROOT).as_posix()
            text = file_path.read_text(encoding="utf-8")
            self.assertNotIn("\r\n", text, f"CRLF detected in {rel}")

            for lineno, line in enumerate(text.splitlines(), start=1):
                stripped = line.strip()
                if stripped.startswith("//") or stripped.startswith("*"):
                    continue
                if "debugger;" in stripped:
                    self.fail(f"{rel}:{lineno}: debugger statement present")
                if re.search(r"[^!=]==[^=]|[^!]!=[^=]", stripped) and "null" not in stripped:
                    self.fail(f"{rel}:{lineno}: non-null loose equality (prefer ===/!==)")
                # Only call check_js_hygiene strictly on non-null comparisons
                if "== null" not in line:
                    for issue in check_js_hygiene(line):
                        self.fail(f"{rel}:{lineno}: {issue}")

            # Verify every named ES import is referenced cleanly
            for imp in re.finditer(
                r"^\s*import\s*\{([^}]+)\}\s*from\s*['\"]([^'\"]+)['\"]\s*;?",
                text,
                flags=re.M | re.S,
            ):
                target = imp.group(2)
                if target.startswith("."):
                    resolved = (file_path.parent / target).resolve()
                    self.assertTrue(
                        resolved.exists(),
                        f"{rel} imports missing relative module {target!r}",
                    )
                rest = text[: imp.start()] + text[imp.end() :]
                for item in imp.group(1).split(","):
                    part = item.strip()
                    if not part:
                        continue
                    local = part.split(" as ")[-1].strip()
                    if local:
                        self.assertRegex(
                            rest,
                            rf"\b{re.escape(local)}\b",
                            f"{rel} has unused ES import {local!r}",
                        )

            # Verify export { ... } bindings exist in the module
            for exp in re.finditer(
                r"^\s*export\s*\{([^}]+)\}\s*;?", text, flags=re.M | re.S
            ):
                after = text[exp.end() : exp.end() + 20].lstrip()
                if after.startswith("from"):
                    continue
                rest = text[: exp.start()] + text[exp.end() :]
                for item in exp.group(1).split(","):
                    sym = item.strip().split(" as ")[0].strip()
                    if sym:
                        self.assertRegex(
                            rest,
                            rf"\b{re.escape(sym)}\b",
                            f"{rel} exports unbound symbol {sym!r}",
                        )

    @unittest.skipUnless(
        HAS_LOCAL_ESLINT and HAS_LOCAL_PRETTIER,
        "ESLint/Prettier Node binaries are not installed in local environment",
    )
    def test_eslint_and_prettier_pass_locally(self) -> None:
        for cmd in (["npm", "run", "lint:js"], ["npm", "run", "format:js:check"]):
            proc = subprocess.run(
                cmd,
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"{' '.join(cmd)} failed:\n{proc.stdout}\n{proc.stderr}",
            )


if __name__ == "__main__":
    unittest.main()
