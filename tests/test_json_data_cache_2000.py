import builtins
import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from utils.ctc_calculator_service import load_calculator_assumptions
from utils.dataset_cache_manager import (
    DatasetCacheError,
    get_json_cache_info,
    load_cached_json,
    reload_json_data_caches,
    validate_json_data_files,
)
from utils.dsa_checklist_service import load_dsa_topics
from utils.role_template_service import load_role_templates


REPO_ROOT = Path(__file__).resolve().parent.parent


class JsonDataCache2000Tests(unittest.TestCase):
    def setUp(self):
        reload_json_data_caches()

    def test_file_is_read_only_once_for_repeated_calls_via_lru_cache(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            sample_path = Path(tmpdir) / "sample_catalog.json"
            sample_path.write_text(json.dumps({"items": ["a", "b", "c"]}), encoding="utf-8")

            reload_json_data_caches(data_dir=tmpdir)
            sample_path.write_text(json.dumps({"items": ["a", "b", "c"]}), encoding="utf-8")

            real_open = builtins.open
            target_resolved = str(sample_path.resolve())
            open_count = {"n": 0}

            def counting_open(file, *args, **kwargs):
                if isinstance(file, (str, os.PathLike)) and str(Path(file).resolve()) == target_resolved:
                    open_count["n"] += 1
                return real_open(file, *args, **kwargs)

            with mock.patch("builtins.open", side_effect=counting_open):
                # Re-clear after writing sample_path cleanly so first call is cold miss
                from utils.dataset_cache_manager import _load_json_once_cached

                _load_json_once_cached.cache_clear()
                first = load_cached_json(sample_path)
                second = load_cached_json(sample_path)
                third = load_cached_json(sample_path)
                fourth = load_cached_json(sample_path)

            self.assertEqual(open_count["n"], 1)
            self.assertEqual(first, {"items": ["a", "b", "c"]})
            self.assertEqual(second, first)
            self.assertEqual(third, first)
            self.assertEqual(fourth, first)

            info = get_json_cache_info()["lru_cache"]
            self.assertEqual(info["misses"], 1)
            self.assertGreaterEqual(info["hits"], 3)

    def test_services_read_real_data_files_once_across_repeated_calls(self):
        from utils.dataset_cache_manager import _load_json_once_cached

        _load_json_once_cached.cache_clear()
        dsa_path = str((REPO_ROOT / "data" / "dsa_topics.json").resolve())
        roles_path = str((REPO_ROOT / "data" / "role_templates.json").resolve())
        salary_path = str((REPO_ROOT / "data" / "salary_calculator_assumptions.json").resolve())

        counts = {dsa_path: 0, roles_path: 0, salary_path: 0}
        real_open = builtins.open

        def tracking_open(file, *args, **kwargs):
            if isinstance(file, (str, os.PathLike)):
                resolved = str(Path(file).resolve())
                if resolved in counts:
                    counts[resolved] += 1
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=tracking_open):
            for _ in range(5):
                dsa = load_dsa_topics()
                roles = load_role_templates()
                assumptions = load_calculator_assumptions()
                self.assertIn("topics", dsa)
                self.assertTrue(len(roles) > 0)
                self.assertIn("tax_slabs", assumptions)

        self.assertEqual(counts[dsa_path], 1)
        self.assertEqual(counts[roles_path], 1)
        self.assertEqual(counts[salary_path], 1)

    def test_reload_mechanism_refreshes_cache_when_file_updates(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_file = Path(tmpdir) / "config_catalog.json"
            data_file.write_text(json.dumps({"version": 1}), encoding="utf-8")

            from utils.dataset_cache_manager import _load_json_once_cached

            _load_json_once_cached.cache_clear()
            self.assertEqual(load_cached_json(data_file), {"version": 1})

            # Update file on disk — cached value stays v1 until explicit reload
            data_file.write_text(json.dumps({"version": 2}), encoding="utf-8")
            self.assertEqual(load_cached_json(data_file), {"version": 1})

            # Trigger documented reload mechanism
            report = reload_json_data_caches(data_dir=tmpdir)
            self.assertTrue(report["reloaded"])
            self.assertTrue(report["validation"]["valid"])
            self.assertEqual(load_cached_json(data_file), {"version": 2})

    def test_invalid_json_reported_at_startup_with_exact_filename(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            good_file = Path(tmpdir) / "valid_rules.json"
            bad_file = Path(tmpdir) / "broken_rules.json"
            good_file.write_text(json.dumps({"ok": True}), encoding="utf-8")
            bad_file.write_text("{not valid json!!!", encoding="utf-8")

            with self.assertLogs("utils.dataset_cache_manager", level=logging.ERROR) as log_cm:
                summary = validate_json_data_files(data_dir=tmpdir, raise_on_error=False)

            self.assertFalse(summary["valid"])
            self.assertEqual(summary["checked_count"], 2)
            self.assertEqual(summary["valid_count"], 1)
            self.assertEqual(len(summary["invalid_files"]), 1)
            self.assertEqual(summary["invalid_files"][0]["file_name"], "broken_rules.json")
            self.assertTrue(any("broken_rules.json" in msg for msg in log_cm.output))

            with self.assertRaises(DatasetCacheError) as exc_ctx:
                validate_json_data_files(data_dir=tmpdir, raise_on_error=True)
            self.assertIn("broken_rules.json", str(exc_ctx.exception))

    def test_repo_data_files_validate_and_admin_reload_and_docs_wired(self):
        summary = validate_json_data_files(data_dir=REPO_ROOT / "data", raise_on_error=False)
        self.assertTrue(summary["valid"], f"Unexpected invalid JSON in data/: {summary['invalid_files']}")
        self.assertGreaterEqual(summary["checked_count"], 20)

        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        admin_src = (REPO_ROOT / "routes" / "admin.py").read_text(encoding="utf-8")
        doc_src = (REPO_ROOT / "docs" / "PERFORMANCE_TUNING_GUIDE.md").read_text(encoding="utf-8")

        self.assertIn("validate_json_data_files", init_src)
        self.assertIn("/api/admin/cache/reload-data", admin_src)
        self.assertIn("reload_json_data_caches", admin_src)
        self.assertIn("/api/admin/cache/reload-data", doc_src)
        self.assertIn("lru_cache", doc_src)


if __name__ == "__main__":
    unittest.main()
