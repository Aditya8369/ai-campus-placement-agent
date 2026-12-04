"""
Tests for Job Description Length Limit & Truncation Notice (#1244).
Covers under-limit, equal-to-limit, and over-limit inputs in Python,
trimming (`head` and `head_tail`) behavior, client pre-trim metadata,
HTML template warnings/confirmations and dashboard truncation notice rendering.
"""

import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.job_description_limits import (
    JOB_DESCRIPTION_MAX_CHARS,
    build_jd_truncation_metadata,
    prepare_job_description,
    resolve_submitted_job_description,
)


class TestJobDescriptionLimits(unittest.TestCase):
    def test_under_limit_shows_no_truncation_and_is_unchanged(self):
        jd = "Looking for backend Python engineer with SQL experience."
        info = prepare_job_description(jd)
        self.assertEqual(info["text"], jd)
        self.assertEqual(info["original_length"], len(jd))
        self.assertEqual(info["final_length"], len(jd))
        self.assertFalse(info["was_truncated"])
        self.assertEqual(info["ignored_chars"], 0)
        self.assertEqual(info["strategy"], "none")
        self.assertIsNone(build_jd_truncation_metadata(info))

    def test_equal_to_limit_shows_no_truncation_and_is_unchanged(self):
        jd = "x" * JOB_DESCRIPTION_MAX_CHARS
        info = prepare_job_description(jd)
        self.assertEqual(info["text"], jd)
        self.assertEqual(info["original_length"], JOB_DESCRIPTION_MAX_CHARS)
        self.assertEqual(info["final_length"], JOB_DESCRIPTION_MAX_CHARS)
        self.assertFalse(info["was_truncated"])
        self.assertEqual(info["ignored_chars"], 0)
        self.assertIsNone(build_jd_truncation_metadata(info))

    def test_over_limit_head_truncation_records_ignored_count(self):
        jd = "INTRO_HEADER " + ("k" * (JOB_DESCRIPTION_MAX_CHARS + 487))
        info = prepare_job_description(jd, strategy="head")
        self.assertTrue(info["was_truncated"])
        self.assertEqual(info["original_length"], len(jd))
        self.assertEqual(info["final_length"], JOB_DESCRIPTION_MAX_CHARS)
        self.assertEqual(info["ignored_chars"], len(jd) - JOB_DESCRIPTION_MAX_CHARS)
        self.assertEqual(info["strategy"], "head")
        self.assertTrue(info["text"].startswith("INTRO_HEADER"))

        meta = build_jd_truncation_metadata(info)
        self.assertIsNotNone(meta)
        self.assertTrue(meta["was_truncated"])
        self.assertEqual(meta["ignored_chars"], info["ignored_chars"])

    def test_over_limit_head_tail_preserves_beginning_and_ending(self):
        jd = "ROLE_INTRO_TEXT " + ("z" * 16500) + " REQUIRED_END_SKILLS_K8S"
        info = prepare_job_description(jd, strategy="head_tail")
        self.assertTrue(info["was_truncated"])
        self.assertEqual(info["strategy"], "head_tail")
        self.assertLessEqual(info["final_length"], JOB_DESCRIPTION_MAX_CHARS)
        self.assertEqual(info["ignored_chars"], len(jd) - JOB_DESCRIPTION_MAX_CHARS)
        self.assertIn("ROLE_INTRO_TEXT", info["text"])
        self.assertIn("REQUIRED_END_SKILLS_K8S", info["text"])

    def test_resolve_submitted_preserves_client_pretrim_metadata(self):
        trimmed_body = "ROLE_INTRO_TEXT\n...\nREQUIRED_END_SKILLS_K8S"
        info = resolve_submitted_job_description(
            trimmed_body,
            client_was_truncated="true",
            client_original_length="18200",
            client_strategy="head_tail",
        )
        self.assertTrue(info["was_truncated"])
        self.assertEqual(info["original_length"], 18200)
        self.assertEqual(info["ignored_chars"], 3200)
        self.assertEqual(info["strategy"], "head_tail")

        # Non-over-limit client claims are ignored so short JDs stay unflagged
        clean_info = resolve_submitted_job_description(
            "Short JD",
            client_was_truncated="true",
            client_original_length="120",
        )
        self.assertFalse(clean_info["was_truncated"])


class TestJobDescriptionTemplatesAndNotice(unittest.TestCase):
    def _build_jinja_env(self):
        env = Environment(loader=FileSystemLoader(str(PROJECT_ROOT / "templates")))
        env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"
        env.globals["request"] = types.SimpleNamespace(path="/")
        env.globals["csrf_token"] = lambda: "test-csrf"
        env.globals["session"] = {}
        env.globals["get_flashed_messages"] = lambda **kw: []
        env.filters["safe_url"] = lambda url: url if str(url or "").startswith(("http://", "https://")) else "#"
        return env

    def test_index_template_has_counter_limit_warning_and_confirmation_controls(self):
        html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        self.assertIsNotNone(soup.find(id="jdCurrentChars"))
        self.assertIsNotNone(soup.find(id="jdMaxChars"))
        self.assertIsNotNone(soup.find(id="jdCharLimitWarning"))
        self.assertIn("d-none", soup.find(id="jdCharLimitWarning").get("class", []))
        self.assertIsNotNone(soup.find(id="jdIgnoredCharsCount"))
        self.assertIsNotNone(soup.find(id="btnTrimJdHead"))
        self.assertIsNotNone(soup.find(id="btnTrimJdHeadTail"))
        self.assertIsNotNone(soup.find(id="jdTruncationConfirmCheck"))

        analysis_js = (PROJECT_ROOT / "static" / "js" / "modules" / "analysis.js").read_text(encoding="utf-8")
        self.assertIn("jdTruncationConfirmCheck", analysis_js)
        self.assertIn("analyzeJdLength", analysis_js)
        self.assertIn("trimJdHeadAndTail", analysis_js)

    def test_dashboard_truncation_notice_shows_only_when_truncated(self):
        dash_src = (PROJECT_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("jdTruncationNoticeBanner", dash_src)
        self.assertIn("jd_trunc.original_length", dash_src)
        self.assertIn("jd_trunc.ignored_chars", dash_src)

        # Render the notice snippet independently via Jinja to verify under-limit vs truncated output
        start_marker = "{% set jd_trunc ="
        end_marker = "<!-- Prompt Injection / Security Warning Banner"
        snippet = dash_src[dash_src.index(start_marker):dash_src.index(end_marker)]

        env = self._build_jinja_env()
        tpl = env.from_string(snippet)

        rendered_clean = tpl.render(jd_truncation=None, result={})
        self.assertNotIn("jdTruncationNoticeBanner", rendered_clean)

        rendered_truncated = tpl.render(
            jd_truncation={
                "was_truncated": True,
                "original_length": 17500,
                "final_length": 15000,
                "limit": 15000,
                "ignored_chars": 2500,
                "strategy": "head_tail",
            },
            result={},
        )
        soup = BeautifulSoup(rendered_truncated, "html.parser")
        banner = soup.find(id="jdTruncationNoticeBanner")
        self.assertIsNotNone(banner)
        txt = banner.get_text(" ", strip=True)
        self.assertIn("17500", txt)
        self.assertIn("2500", txt)
        self.assertIn("15000", txt)
        self.assertIn("first & last sections", txt)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed in offline test environment")
    def test_node_jd_limit_suite(self):
        proc = subprocess.run(
            ["node", "--test", "tests/js/jd_limit.test.mjs"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
