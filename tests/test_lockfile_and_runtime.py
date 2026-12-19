"""Tests for hashed dependency lockfile, CI hash enforcement, and documentation (#2066)."""

from pathlib import Path
import tempfile
import unittest

from utils.lockfile_validator import (
    main as lockfile_main,
    validate_runtime_and_lockfile,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class LockfileAndRuntimeTests(unittest.TestCase):
    def test_repo_runtime_pin_and_lockfile_are_valid(self):
        ok, errors = validate_runtime_and_lockfile()
        self.assertTrue(ok, f"Unexpected lockfile errors: {errors}")
        self.assertEqual(errors, [])

    def test_out_of_date_lockfile_fails_check(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            py_ver = tmp / ".python-version"
            rt = tmp / "runtime.txt"
            req = tmp / "requirements.txt"
            lock = tmp / "requirements-lock.txt"

            py_ver.write_text("3.11.9\n", encoding="utf-8")
            rt.write_text("python-3.11.9\n", encoding="utf-8")
            req.write_text("Flask>=3.0.0\nrequests>=2.31.0\n", encoding="utf-8")
            lock.write_text(
                "Flask==3.1.3 \\\n"
                "    --hash=sha256:f4bcbefc124291925f1a26446da31a5178f9483862233b23c0c96a20701f670c\n",
                encoding="utf-8",
            )

            ok, errors = validate_runtime_and_lockfile(
                python_version_path=py_ver,
                runtime_path=rt,
                requirements_path=req,
                lockfile_path=lock,
            )
            self.assertFalse(ok)
            self.assertTrue(any("requests" in e and "out of date" in e.lower() for e in errors))

            exit_code = lockfile_main([
                "--python-version", str(py_ver),
                "--runtime", str(rt),
                "--requirements", str(req),
                "--lockfile", str(lock),
            ])
            self.assertEqual(exit_code, 1)

    def test_rejects_unpinned_missing_and_malformed_hashes_in_lockfile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            py_ver = tmp / ".python-version"
            rt = tmp / "runtime.txt"
            req = tmp / "requirements.txt"
            lock = tmp / "requirements-lock.txt"

            py_ver.write_text("3.11.9\n", encoding="utf-8")
            rt.write_text("python-3.11.9\n", encoding="utf-8")
            req.write_text("Flask>=3.0.0\n", encoding="utf-8")

            # Unpinned constraint inside lockfile
            lock.write_text("Flask>=3.0.0\n", encoding="utf-8")
            ok_unpinned, err_unpinned = validate_runtime_and_lockfile(
                python_version_path=py_ver,
                runtime_path=rt,
                requirements_path=req,
                lockfile_path=lock,
            )
            self.assertFalse(ok_unpinned)
            self.assertTrue(any("unpinned" in e.lower() for e in err_unpinned))

            # Pinned without hashes
            lock.write_text("Flask==3.1.3\n", encoding="utf-8")
            ok_nohash, err_nohash = validate_runtime_and_lockfile(
                python_version_path=py_ver,
                runtime_path=rt,
                requirements_path=req,
                lockfile_path=lock,
            )
            self.assertFalse(ok_nohash)
            self.assertTrue(any("no --hash" in e.lower() or "missing --hash" in e.lower() for e in err_nohash))

            # Malformed sha256 digest
            lock.write_text("Flask==3.1.3 \\\n    --hash=sha256:not-a-valid-digest\n", encoding="utf-8")
            ok_badhash, err_badhash = validate_runtime_and_lockfile(
                python_version_path=py_ver,
                runtime_path=rt,
                requirements_path=req,
                lockfile_path=lock,
            )
            self.assertFalse(ok_badhash)
            self.assertTrue(any("malformed --hash" in e.lower() for e in err_badhash))

    def test_ci_workflows_install_with_hash_checking(self):
        workflows_dir = REPO_ROOT / ".github" / "workflows"
        for wf_path in sorted(workflows_dir.glob("*.yml")):
            content = wf_path.read_text(encoding="utf-8")
            if "pip install -r requirements.txt" in content:
                self.assertIn(
                    "--require-hashes",
                    content,
                    f"{wf_path.name} installs requirements.txt without --require-hashes",
                )
                self.assertIn(
                    "requirements-lock.txt",
                    content,
                    f"{wf_path.name} missing requirements-lock.txt",
                )

    def test_ci_workflow_contributing_and_readme_document_lockfile_and_updates(self):
        ci_yml = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("utils/lockfile_validator.py", ci_yml)
        self.assertIn("requirements-lock.txt", ci_yml)
        self.assertIn("--require-hashes", ci_yml)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(".python-version", readme)
        self.assertIn("requirements-lock.txt", readme)
        self.assertIn("Updating Dependencies", readme)

        contributing = (REPO_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("requirements-lock.txt", contributing)
        self.assertIn("pip-compile --generate-hashes", contributing)
        self.assertIn("--require-hashes", contributing)
        self.assertIn("utils/lockfile_validator.py", contributing)

    def test_config_imports_cleanly_with_current_env(self):
        import config  # noqa: F401

        self.assertTrue(hasattr(config.Config, "CODING_PROFILE_CACHE_TTL_SECONDS"))


if __name__ == "__main__":
    unittest.main()
