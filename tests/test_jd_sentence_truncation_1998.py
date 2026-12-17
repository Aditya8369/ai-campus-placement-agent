import unittest
from pathlib import Path

from utils.job_description_limits import (
    JOB_DESCRIPTION_MAX_CHARS,
    build_jd_truncation_metadata,
    prepare_job_description,
)


REPO_ROOT = Path(__file__).resolve().parent.parent


class JobDescriptionSentenceTruncation1998Tests(unittest.TestCase):
    def test_below_limit_at_limit_and_over_limit_boundaries(self):
        below = "We build distributed Python APIs. Strong SQL and Docker experience required."
        below_info = prepare_job_description(below, max_chars=200)
        self.assertFalse(below_info["was_truncated"])
        self.assertEqual(below_info["text"], below)
        self.assertEqual(below_info["used_chars"], len(below))
        self.assertEqual(below_info["used_percentage"], 100.0)
        self.assertIsNone(build_jd_truncation_metadata(below_info))

        at_limit = "A" * 120
        at_info = prepare_job_description(at_limit, max_chars=120)
        self.assertFalse(at_info["was_truncated"])
        self.assertEqual(at_info["text"], at_limit)
        self.assertEqual(at_info["used_chars"], 120)
        self.assertEqual(at_info["ignored_chars"], 0)
        self.assertIsNone(build_jd_truncation_metadata(at_info))

        s1 = "First requirement covers backend Python microservices with Flask and PostgreSQL."
        s2 = "Second requirement covers container orchestration and CI/CD reliability checks."
        s3 = "Third requirement covers long trailing boilerplate about benefits and office snacks."
        over_text = f"{s1} {s2} {s3}"
        # Limit cuts inside s3 -> should snap cleanly backward to end of s2.
        max_len = len(s1) + 1 + len(s2) + 20
        over_info = prepare_job_description(over_text, max_chars=max_len, strategy="head")

        self.assertTrue(over_info["was_truncated"])
        self.assertTrue(over_info["sentence_boundary"])
        self.assertTrue(over_info["text"].endswith("CI/CD reliability checks."))
        self.assertNotIn("office snacks", over_info["text"])
        self.assertEqual(over_info["used_chars"], len(over_info["text"]))
        self.assertEqual(over_info["final_length"], len(over_info["text"]))
        self.assertEqual(over_info["ignored_chars"], len(over_text) - len(over_info["text"]))
        self.assertGreater(over_info["used_percentage"], 50.0)
        self.assertLess(over_info["used_percentage"], 100.0)

        meta = build_jd_truncation_metadata(over_info)
        self.assertIsNotNone(meta)
        self.assertTrue(meta["sentence_boundary"])
        self.assertEqual(meta["used_chars"], over_info["final_length"])
        self.assertEqual(meta["used_percentage"], over_info["used_percentage"])

    def test_head_tail_truncation_snaps_to_sentence_boundaries(self):
        s_intro = "Intro overview describes our core engineering mission and product team."
        s_extra = "Extra middle context describes legacy migration notes across older modules."
        s_mid = " ".join(["Middle paragraph filler words."] * 15)
        s_tail_skip = "Tail lead fragment about bonus."
        s_req = "Final requirement lists Python, SQL, Kubernetes, and system design skills."
        combined = f"{s_intro} {s_extra} {s_mid} {s_tail_skip} {s_req}"

        limit = 210
        info = prepare_job_description(combined, max_chars=limit, strategy="head_tail")
        self.assertTrue(info["was_truncated"])
        self.assertTrue(info["sentence_boundary"])
        self.assertLessEqual(info["final_length"], limit)
        self.assertIn("mission and product team.", info["text"])
        self.assertIn("system design skills.", info["text"])

    def test_js_live_counter_sentence_helpers_and_dashboard_used_percentage(self):
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        dash_html = (REPO_ROOT / "templates" / "dashboard.html").read_text(encoding="utf-8")
        jd_js = (REPO_ROOT / "static" / "js" / "modules" / "jd_limit.js").read_text(encoding="utf-8")
        coordinator_src = (REPO_ROOT / "agents" / "coordinator.py").read_text(encoding="utf-8")

        # Live counter showing current length & limit
        self.assertIn('id="jdCurrentChars"', index_html)
        self.assertIn('id="jdMaxChars"', index_html)
        self.assertIn("truncateHeadAtSentence", jd_js)
        self.assertIn("truncateTailAtSentence", jd_js)
        self.assertIn("sentenceBoundary", jd_js)

        # Dashboard states exact used chars & percentage
        self.assertIn("jd_used_pct", dash_html)
        self.assertIn("Used <strong>{{ jd_trunc.final_length }}</strong>", dash_html)
        self.assertIn("prepare_job_description", coordinator_src)
        self.assertEqual(JOB_DESCRIPTION_MAX_CHARS, 15000)


if __name__ == "__main__":
    unittest.main()
