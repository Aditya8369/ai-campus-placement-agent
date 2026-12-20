"""Automated audit ensuring all os.getenv/os.environ keys are documented (#2309)."""

from __future__ import annotations

import pathlib
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestEnvExampleCoverage2309(unittest.TestCase):
    """Verify every env var in code appears in .env.example (commented) or allowlist."""

    def test_all_code_env_keys_documented_in_env_example_or_allowlist(self) -> None:
        from utils.env_audit import audit_env_configuration

        result = audit_env_configuration(REPO_ROOT)

        missing_names = [item["key"] for item in result["missing_keys"]]
        missing_detail = "; ".join(
            f"{item['key']} ({', '.join(item['locations'][:3])})"
            for item in result["missing_keys"]
        )
        self.assertEqual(
            missing_names,
            [],
            f"Undocumented environment variable key(s) missing from .env.example "
            f"and .env-audit-allowlist.json: {missing_detail}",
        )
        self.assertEqual(
            result["uncommented_keys"],
            [],
            f"Keys in .env.example missing a preceding # comment: {result['uncommented_keys']}",
        )
        self.assertEqual(
            result["blank_allowlist_reasons"],
            [],
            f"Allowlisted env keys must include a reason: {result['blank_allowlist_reasons']}",
        )
        self.assertTrue(result["passed"])
        self.assertGreater(result["code_keys_count"], 150)

    def test_audit_reports_missing_and_uncommented_key_names(self) -> None:
        from utils.env_audit import audit_env_configuration, scan_env_keys_in_source

        refs = scan_env_keys_in_source(
            'import os\nX = os.getenv("MISSING_APP_FLAG")\nY = os.environ["ANOTHER_SECRET_TOKEN"]\n',
            "sample.py",
        )
        self.assertEqual(sorted(refs.keys()), ["ANOTHER_SECRET_TOKEN", "MISSING_APP_FLAG"])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            (tmp / "sample.py").write_text(
                'import os\nA = os.getenv("UNLISTED_REQUIRED_VAR")\nB = os.environ.get("UNCOMMENTED_VAR")\n',
                encoding="utf-8",
            )
            env_file = tmp / ".env.example"
            env_file.write_text("UNCOMMENTED_VAR=1\n", encoding="utf-8")
            allowlist_file = tmp / ".env-audit-allowlist.json"
            allowlist_file.write_text('{"allowlist": {}}\n', encoding="utf-8")

            result = audit_env_configuration(
                tmp,
                env_example_path=env_file,
                allowlist_path=allowlist_file,
                scan_dirs=(),
                top_files=("sample.py",),
            )

            self.assertFalse(result["passed"])
            self.assertEqual(
                [item["key"] for item in result["missing_keys"]],
                ["UNLISTED_REQUIRED_VAR"],
            )
            self.assertEqual(result["uncommented_keys"], ["UNCOMMENTED_VAR"])


if __name__ == "__main__":
    unittest.main()
