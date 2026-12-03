from contextlib import redirect_stdout
import io
from pathlib import Path
import unittest

from utils.feature_flags import (
    FEATURE_FLAG_DEFINITIONS,
    get_feature_flags,
    get_flag_for_path,
    is_feature_enabled,
    log_enabled_feature_flags,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class FeatureFlagsTests(unittest.TestCase):
    def test_default_flag_values(self):
        flags = get_feature_flags({})
        self.assertEqual(set(flags.keys()), set(FEATURE_FLAG_DEFINITIONS.keys()))
        for name, defn in FEATURE_FLAG_DEFINITIONS.items():
            self.assertEqual(flags[name], defn.default)

    def test_overridden_flag_values_via_env_and_feature_flags_list(self):
        flags = get_feature_flags({
            "FEATURE_AI_FEATURES": "false",
            "FEATURE_DEMO_MODE": "0",
            "FEATURE_APTITUDE": "no",
            "FEATURE_CODING_PRACTICE": "off",
            "FEATURE_FLAGS": "mock_interview=false,gd_practice=0",
        })
        self.assertFalse(flags["ai_features"])
        self.assertFalse(flags["demo_mode"])
        self.assertFalse(flags["aptitude"])
        self.assertFalse(flags["coding_practice"])
        self.assertFalse(flags["mock_interview"])
        self.assertFalse(flags["gd_practice"])
        self.assertTrue(flags["github_analyzer"])

    def test_unknown_flags_are_ignored_with_warning(self):
        with self.assertLogs("utils.feature_flags", level="WARNING") as cm:
            flags = get_feature_flags({
                "FEATURE_UNKNOWN_XYZ": "true",
                "FEATURE_FLAGS": "ghost_feature=true,ai_features=false",
            })
            unknown_enabled = is_feature_enabled("totally_unknown_flag", {})

        self.assertFalse(unknown_enabled)
        self.assertNotIn("unknown_xyz", flags)
        self.assertNotIn("ghost_feature", flags)
        self.assertFalse(flags["ai_features"])
        joined_logs = "\n".join(cm.output)
        self.assertIn("FEATURE_UNKNOWN_XYZ", joined_logs)
        self.assertIn("ghost_feature", joined_logs)
        self.assertIn("totally_unknown_flag", joined_logs)

    def test_startup_logging_prints_enabled_names_without_secrets(self):
        flags = {
            "ai_features": False,
            "aptitude": True,
            "demo_mode": True,
        }
        buf = io.StringIO()
        with self.assertLogs("utils.feature_flags", level="INFO") as cm:
            with redirect_stdout(buf):
                enabled = log_enabled_feature_flags(flags)

        self.assertEqual(enabled, ["aptitude", "demo_mode"])
        output = buf.getvalue() + "\n".join(cm.output)
        self.assertIn("aptitude", output)
        self.assertIn("demo_mode", output)
        self.assertNotIn("ai_features", output)
        self.assertNotIn("GEMINI_API_KEY", output)

    def test_route_path_mapping_and_unprotected_routes(self):
        self.assertEqual(get_flag_for_path("/analyze"), "ai_features")
        self.assertEqual(get_flag_for_path("/demo"), "demo_mode")
        self.assertEqual(get_flag_for_path("/github-analyzer"), "github_analyzer")
        self.assertEqual(get_flag_for_path("/aptitude/start"), "aptitude")
        self.assertEqual(get_flag_for_path("/coding-practice"), "coding_practice")
        self.assertEqual(get_flag_for_path("/group-discussion"), "gd_practice")
        self.assertEqual(get_flag_for_path("/applications"), "job_tracker")
        self.assertIsNone(get_flag_for_path("/"))
        self.assertIsNone(get_flag_for_path("/login"))

    def test_ui_templates_routes_and_readme_integration(self):
        routes_init = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("inject_feature_flags", routes_init)
        self.assertIn("enforce_feature_flags", routes_init)
        self.assertIn("log_enabled_feature_flags", routes_init)

        base_html = (REPO_ROOT / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn("feature_flags.get('aptitude'", base_html)
        self.assertIn("feature_flags.get('gd_practice'", base_html)

        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("feature_flags.get('demo_mode'", index_html)
        self.assertIn("feature_flags.get('github_analyzer'", index_html)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for defn in FEATURE_FLAG_DEFINITIONS.values():
            self.assertIn(defn.env_var, readme)


if __name__ == "__main__":
    unittest.main()
