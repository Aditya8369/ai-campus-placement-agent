import io
import json
import logging
import os
import sys
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.github_resume_service import analyze_github_for_resume

ROOT_DIR = Path(__file__).resolve().parent.parent


class _FakeHTTPResponse:
    def __init__(self, payload: object, status: int = 200):
        self._bytes = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestGitHubResumeService(unittest.TestCase):
    def test_suggests_top_3_repos_with_draft_bullets_and_flags_missing_docs(self):
        recent = (datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        old = (datetime.now(timezone.utc) - timedelta(days=240)).strftime("%Y-%m-%dT%H:%M:%SZ")

        repos_payload = [
            {
                "name": "campus-api",
                "html_url": "https://github.com/octocat/campus-api",
                "language": "Python",
                "topics": ["flask", "postgresql"],
                "description": "Build a placement API with Flask and PostgreSQL",
                "stargazers_count": 18,
                "forks_count": 4,
                "pushed_at": recent,
                "fork": False,
                "has_readme": True,
            },
            {
                "name": "ml-ranker",
                "html_url": "https://github.com/octocat/ml-ranker",
                "language": "Python",
                "topics": ["pytorch", "nlp"],
                "description": "Rank candidate resumes with PyTorch",
                "stargazers_count": 12,
                "forks_count": 2,
                "pushed_at": recent,
                "fork": False,
                "has_readme": True,
            },
            {
                "name": "react-tracker",
                "html_url": "https://github.com/octocat/react-tracker",
                "language": "TypeScript",
                "topics": ["react"],
                "description": "Track job applications in React",
                "stargazers_count": 9,
                "forks_count": 1,
                "pushed_at": recent,
                "fork": False,
                "has_readme": False,  # missing README
            },
            {
                "name": "scratch-pad",
                "html_url": "https://github.com/octocat/scratch-pad",
                "language": "Go",
                "topics": [],
                "description": "",  # missing description
                "stargazers_count": 0,
                "forks_count": 0,
                "pushed_at": old,
                "fork": False,
                "has_readme": False,  # missing README
            },
            {
                "name": "forked-lib",
                "language": "Rust",
                "fork": True,
                "stargazers_count": 999,
            },
        ]

        def fake_opener(req, timeout=8.0):
            return _FakeHTTPResponse(repos_payload)

        res = analyze_github_for_resume("https://github.com/octocat", opener=fake_opener)
        self.assertTrue(res["success"])
        self.assertEqual(res["status"], "ok")
        self.assertIn("Python", res["languages"])
        self.assertIn("TypeScript", res["languages"])
        self.assertIn("flask", res["topics"])
        self.assertEqual(res["recent_activity"]["active_repos_90d"], 3)

        # Top 3 non-fork repos selected, each with a draft bullet
        self.assertEqual(len(res["featured_repositories"]), 3)
        featured_names = [r["name"] for r in res["featured_repositories"]]
        self.assertEqual(featured_names, ["campus-api", "ml-ranker", "react-tracker"])
        self.assertNotIn("forked-lib", featured_names)
        for repo in res["featured_repositories"]:
            self.assertTrue(repo["draft_bullet"])

        # Flagged repos lacking README or description
        flagged = {f["name"]: f["issues"] for f in res["flagged_repositories"]}
        self.assertIn("Missing README", flagged["react-tracker"])
        self.assertIn("Missing description", flagged["scratch-pad"])
        self.assertIn("Missing README", flagged["scratch-pad"])

    def test_unknown_and_empty_profiles_show_helpful_message(self):
        def not_found_opener(req, timeout=8.0):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b""))

        res_404 = analyze_github_for_resume("nonexistent-user-xyz", opener=not_found_opener)
        self.assertFalse(res_404["success"])
        self.assertEqual(res_404["status"], "not_found")
        self.assertIn("not found", res_404["message"].lower())

        def empty_opener(req, timeout=8.0):
            return _FakeHTTPResponse([])

        res_empty = analyze_github_for_resume("emptyuser", opener=empty_opener)
        self.assertTrue(res_empty["success"])
        self.assertEqual(res_empty["status"], "empty_profile")
        self.assertIn("no public repositories", res_empty["message"].lower())

    def test_rate_limit_handled_with_friendly_message(self):
        def rate_limit_opener(req, timeout=8.0):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b""))

        res = analyze_github_for_resume("octocat", opener=rate_limit_opener)
        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "rate_limited")
        self.assertIn("rate limit", res["message"].lower())
        self.assertIn("still works", res["message"].lower())

    def test_no_token_or_personal_data_stored_or_logged(self):
        def fake_opener(req, timeout=8.0):
            # Ensure no Authorization header / token is sent
            self.assertNotIn("Authorization", req.headers)
            return _FakeHTTPResponse([])

        with self.assertNoLogs("utils.github_resume_service", level=logging.INFO):
            res = analyze_github_for_resume("private_handle_123", opener=fake_opener)

        serialized = json.dumps(res)
        self.assertNotIn("private_handle_123", serialized)
        self.assertNotIn("token", serialized.lower())
        self.assertNotIn("email", serialized.lower())

    def test_index_template_has_optional_github_username_field(self):
        html = (ROOT_DIR / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('name="github_username"', html)
        self.assertIn('id="githubUsernameInput"', html)


if __name__ == "__main__":
    unittest.main()
