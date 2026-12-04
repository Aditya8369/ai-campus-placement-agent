"""Tests for dead-code (Vulture) and dependency (Deptry) baseline gating (#1144)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts import check_dead_code as cdc  # noqa: E402


class TestDeadCodeAndDependencies(unittest.TestCase):
    """Verify baseline files, allowlists, parsers, and CI fail-on-new-finding behavior."""

    def test_configuration_and_baseline_files_exist_and_parse(self) -> None:
        pyproject_text = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[tool.vulture]", pyproject_text)
        self.assertIn("[tool.deptry]", pyproject_text)
        self.assertIn("DEP002", pyproject_text)

        whitelist_path = PROJECT_ROOT / ".vulture-whitelist.py"
        self.assertTrue(whitelist_path.is_file())
        compile(whitelist_path.read_text(encoding="utf-8"), str(whitelist_path), "exec")

        v_data = json.loads((PROJECT_ROOT / ".vulture-baseline.json").read_text(encoding="utf-8"))
        self.assertIsInstance(v_data.get("entries"), list)
        self.assertGreater(len(v_data["entries"]), 0)
        for item in v_data["entries"][:20]:
            self.assertIn("path", item)
            self.assertIn("kind", item)
            self.assertIn("symbol", item)

        d_data = json.loads((PROJECT_ROOT / ".deptry-baseline.json").read_text(encoding="utf-8"))
        self.assertIsInstance(d_data.get("entries"), list)
        self.assertGreater(len(d_data["entries"]), 0)
        for item in d_data["entries"]:
            self.assertIn(item.get("rule"), ("DEP001", "DEP002", "DEP003", "DEP004"))
            self.assertTrue(item.get("module"))
            self.assertTrue(item.get("reason"))

        doc_path = PROJECT_ROOT / "docs" / "DEAD_CODE_AND_DEPENDENCIES.md"
        self.assertTrue(doc_path.is_file())
        self.assertIn(".vulture-whitelist.py", doc_path.read_text(encoding="utf-8"))

    def test_vulture_parser_normalizes_findings_and_ignores_tests(self) -> None:
        raw_stdout = "\n".join(
            [
                "routes/admin.py:12: unused import 'io' (90% confidence)",
                "utils/helpers.py:44: unused function 'legacy_fn' (60% confidence)",
                "utils/helpers.py:90: unused method 'old_method' (60% confidence)",
                "utils/database.py:3888: unreachable code after 'return' (100% confidence)",
                "tests/test_sample.py:5: unused import 'sys' (90% confidence)",
            ]
        )
        parsed = cdc.parse_vulture_output(raw_stdout)
        self.assertEqual(len(parsed), 4)
        self.assertEqual(parsed[0]["kind"], "unused_import")
        self.assertEqual(parsed[0]["symbol"], "io")
        self.assertEqual(parsed[1]["kind"], "unused_callable")
        self.assertEqual(parsed[2]["kind"], "unused_callable")
        self.assertEqual(parsed[3]["kind"], "unreachable_code")
        self.assertEqual(parsed[3]["symbol"], "")

    def test_baseline_filter_is_line_invariant_and_flags_new_vulture_findings(self) -> None:
        baseline = [
            {"path": "utils/foo.py", "kind": "unused_callable", "symbol": "legacy_fn", "line": 10}
        ]
        # Line shifted from 10 to 55 -> still matches baseline.
        shifted_findings = [
            {
                "path": "utils/foo.py",
                "kind": "unused_callable",
                "symbol": "legacy_fn",
                "line": 55,
                "confidence": 60,
            }
        ]
        new_f, matched, resolved = cdc.filter_new_findings(
            shifted_findings, baseline, cdc.vulture_finding_key
        )
        self.assertEqual(new_f, [])
        self.assertEqual(matched, 1)
        self.assertEqual(resolved, [])

        # Introduce a brand-new unused function -> must fail CI.
        with_new = shifted_findings + [
            {
                "path": "utils/foo.py",
                "kind": "unused_callable",
                "symbol": "dead_new_fn",
                "line": 80,
                "confidence": 60,
            }
        ]
        new_f, matched, _ = cdc.filter_new_findings(with_new, baseline, cdc.vulture_finding_key)
        self.assertEqual(len(new_f), 1)
        self.assertEqual(new_f[0]["symbol"], "dead_new_fn")
        self.assertEqual(matched, 1)

    def test_deptry_parser_and_baseline_filtering(self) -> None:
        sample_json = [
            {
                "error": {"code": "DEP001", "message": "'requests' imported but missing"},
                "module": "requests",
                "location": {"file": "agents/github_agent.py", "line": 13, "column": 1},
            },
            {
                "error": {"code": "DEP002", "message": "'unusedpkg' declared but unused"},
                "module": "unusedpkg",
                "location": {"file": "pyproject.toml", "line": 45, "column": 1},
            },
        ]
        parsed = cdc.parse_deptry_report(sample_json)
        self.assertEqual(len(parsed), 2)
        baseline = [{"rule": "DEP001", "module": "requests", "path": "agents/github_agent.py"}]
        new_f, matched, _ = cdc.filter_new_findings(parsed, baseline, cdc.deptry_finding_key)
        self.assertEqual(matched, 1)
        self.assertEqual(len(new_f), 1)
        self.assertEqual(new_f[0]["rule"], "DEP002")
        self.assertEqual(new_f[0]["module"], "unusedpkg")

    def test_run_checks_returns_zero_on_baseline_and_one_on_new_findings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            v_base = tmp / "v.json"
            d_base = tmp / "d.json"
            summary = tmp / "summary.md"

            cdc.save_baseline_entries(
                v_base,
                "test",
                [{"path": "utils/mod.py", "kind": "unused_import", "symbol": "os", "line": 1}],
                sort_key=cdc.vulture_finding_key,
            )
            cdc.save_baseline_entries(
                d_base,
                "test",
                [{"rule": "DEP001", "module": "requests", "path": "utils/mod.py"}],
                sort_key=cdc.deptry_finding_key,
            )

            def clean_runner(cmd, **kwargs):
                if "vulture" in cmd:
                    return SimpleNamespace(
                        returncode=3,
                        stdout="utils/mod.py:9: unused import 'os' (90% confidence)\n",
                        stderr="",
                    )
                out_idx = cmd.index("--json-output") + 1
                Path(cmd[out_idx]).write_text(
                    json.dumps(
                        [
                            {
                                "error": {"code": "DEP001", "message": "missing"},
                                "module": "requests",
                                "location": {"file": "utils/mod.py", "line": 2},
                            }
                        ]
                    ),
                    encoding="utf-8",
                )
                return SimpleNamespace(returncode=1, stdout="", stderr="")

            rc_ok = cdc.run_checks(
                vulture_baseline_path=v_base,
                deptry_baseline_path=d_base,
                summary_file=str(summary),
                runner=clean_runner,
            )
            self.assertEqual(rc_ok, 0)
            self.assertIn("PASSED", summary.read_text(encoding="utf-8"))

            def failing_runner(cmd, **kwargs):
                if "vulture" in cmd:
                    return SimpleNamespace(
                        returncode=3,
                        stdout="utils/mod.py:25: unused function 'brand_new_dead_helper' (60% confidence)\n",
                        stderr="",
                    )
                out_idx = cmd.index("--json-output") + 1
                Path(cmd[out_idx]).write_text(
                    json.dumps(
                        [
                            {
                                "error": {"code": "DEP002", "message": "unused package"},
                                "module": "ghostpkg",
                                "location": {"file": "pyproject.toml", "line": 10},
                            }
                        ]
                    ),
                    encoding="utf-8",
                )
                return SimpleNamespace(returncode=1, stdout="", stderr="")

            rc_fail = cdc.run_checks(
                vulture_baseline_path=v_base,
                deptry_baseline_path=d_base,
                summary_file=str(summary),
                runner=failing_runner,
            )
            self.assertEqual(rc_fail, 1)
            self.assertIn("FAILED", summary.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
