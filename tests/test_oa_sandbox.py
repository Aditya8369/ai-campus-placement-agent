"""
Unit tests for the browser-only Timed OA Coding Sandbox:
- Starter problems + visible/hidden test cases load from data/oa_coding_problems.json
- Adding a problem requires only editing the data file
- Zero server-side user code execution
- Web Worker timeout termination and network isolation in oa_sandbox_runner.js
- Documentation for adding problems exists
"""

import json
import os
import tempfile
import unittest

from utils.oa_sandbox_loader import DEFAULT_OA_PROBLEMS_PATH, load_oa_problems

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestOaSandbox(unittest.TestCase):
    def test_problems_load_from_data_file_with_visible_and_hidden_tests(self):
        self.assertTrue(os.path.exists(DEFAULT_OA_PROBLEMS_PATH))
        data = load_oa_problems()
        self.assertEqual(data["language"], "javascript")
        self.assertGreaterEqual(len(data["problems"]), 3)
        for prob in data["problems"]:
            self.assertTrue(prob["id"])
            self.assertTrue(prob["starter_code"])
            self.assertTrue(prob["visible_tests"])
            self.assertTrue(prob["hidden_tests"])
            self.assertGreater(prob["time_limit_ms"], 0)

    def test_adding_problem_needs_only_data_file(self):
        custom = {
            "language": "javascript",
            "default_time_limit_ms": 1200,
            "problems": [
                {
                    "id": "custom-add",
                    "title": "Add Two",
                    "difficulty": "Easy",
                    "time_limit_ms": 1200,
                    "function_name": "add",
                    "description": "Return a + b.",
                    "starter_code": "function add(a, b) { return a + b; }",
                    "visible_tests": [{"args": [1, 2], "expected": 3}],
                    "hidden_tests": [{"args": [-1, 1], "expected": 0}],
                }
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(custom, tmp)
            tmp_path = tmp.name

        try:
            loaded = load_oa_problems(data_path=tmp_path)
            self.assertEqual(len(loaded["problems"]), 1)
            self.assertEqual(loaded["problems"][0]["id"], "custom-add")
        finally:
            os.remove(tmp_path)

    def test_no_server_side_execution_and_worker_timeout_present(self):
        with open(os.path.join(REPO_ROOT, "utils", "oa_sandbox_loader.py"), "r", encoding="utf-8") as f:
            loader_src = f.read()
        for forbidden in ("exec(", "eval(", "subprocess"):
            self.assertNotIn(forbidden, loader_src)

        with open(os.path.join(REPO_ROOT, "routes", "coding_practice.py"), "r", encoding="utf-8") as f:
            route_src = f.read()
        self.assertIn('/coding-practice/oa-sandbox", methods=["GET"]', route_src)

        with open(os.path.join(REPO_ROOT, "static", "js", "oa_sandbox_runner.js"), "r", encoding="utf-8") as f:
            worker_js = f.read()
        for token in (
            "new Worker(",
            "worker.terminate()",
            "self.fetch = undefined",
            "self.XMLHttpRequest = undefined",
            "Time limit exceeded",
        ):
            self.assertIn(token, worker_js)

        with open(os.path.join(REPO_ROOT, "templates", "oa_coding_sandbox.html"), "r", encoding="utf-8") as f:
            tmpl = f.read()
        for token in ("oaCountdownTimer", "oaScoreBadge", "oaTimeTaken", "oaResultsList"):
            self.assertIn(token, tmpl)

    def test_adding_problems_doc_exists(self):
        doc_path = os.path.join(REPO_ROOT, "docs", "ADDING_OA_PROBLEMS.md")
        self.assertTrue(os.path.exists(doc_path))
        with open(doc_path, "r", encoding="utf-8") as f:
            doc = f.read()
        self.assertIn("oa_coding_problems.json", doc)
        self.assertIn("hidden_tests", doc)


if __name__ == "__main__":
    unittest.main()
