"""Tests for Issue #1941: public coding profile snapshot next to readiness data."""

import io
import json
import sys
import tempfile
import types
import unittest
import urllib.error
from pathlib import Path

try:
    import dotenv  # noqa: F401
except ImportError:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False
    sys.modules["dotenv"] = _dotenv_stub

from utils.coding_profile_service import (
    build_coding_profile_snapshot,
    clear_coding_profile_cache,
    fetch_platform_profile,
    get_student_coding_handles,
    normalize_coding_handle,
    save_student_coding_handles,
)


REPO_ROOT = Path(__file__).resolve().parents[1]


class _MockResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestCodingProfileSnapshot(unittest.TestCase):
    def setUp(self):
        clear_coding_profile_cache()

    def test_handle_normalization_and_validation(self):
        self.assertEqual(normalize_coding_handle("https://leetcode.com/u/alex_dev/", "leetcode"), ("alex_dev", True))
        self.assertEqual(normalize_coding_handle("https://codeforces.com/profile/tourist", "codeforces"), ("tourist", True))
        self.assertEqual(normalize_coding_handle("bad handle with spaces", "leetcode")[1], False)
        self.assertEqual(normalize_coding_handle("user:secret@host", "codeforces")[1], False)

    def test_fetches_public_stats_with_timeout_and_no_credentials(self):
        observed_requests = []

        def fake_opener(req, timeout=None):
            observed_requests.append((req.full_url, dict(req.header_items()), timeout))
            if "leetcode.com/graphql" in req.full_url:
                return _MockResponse(
                    {
                        "data": {
                            "matchedUser": {
                                "username": "alex_dev",
                                "profile": {"ranking": 12450},
                                "submitStatsGlobal": {
                                    "acSubmissionNum": [
                                        {"difficulty": "All", "count": 150},
                                        {"difficulty": "Easy", "count": 60},
                                        {"difficulty": "Medium", "count": 70},
                                        {"difficulty": "Hard", "count": 20},
                                    ]
                                },
                            },
                            "userContestRanking": {"rating": 1842.6, "attendedContestsCount": 14},
                        }
                    }
                )
            if "user.info" in req.full_url:
                return _MockResponse({"status": "OK", "result": [{"handle": "alex_cf", "rating": 1620, "rank": "expert"}]})
            if "user.status" in req.full_url:
                return _MockResponse(
                    {
                        "status": "OK",
                        "result": [
                            {"verdict": "OK", "problem": {"contestId": 1, "index": "A", "name": "Watermelon", "rating": 800}},
                            {"verdict": "OK", "problem": {"contestId": 1, "index": "A", "name": "Watermelon", "rating": 800}},
                            {"verdict": "WRONG_ANSWER", "problem": {"contestId": 2, "index": "B", "name": "Skip", "rating": 1400}},
                            {"verdict": "OK", "problem": {"contestId": 3, "index": "C", "name": "Med", "rating": 1500}},
                            {"verdict": "OK", "problem": {"contestId": 4, "index": "D", "name": "HardProb", "rating": 1900}},
                        ],
                    }
                )
            raise AssertionError(f"Unexpected URL {req.full_url}")

        snapshot = build_coding_profile_snapshot(
            {"leetcode": "https://leetcode.com/u/alex_dev", "codeforces": "alex_cf"},
            timeout_seconds=4.5,
            opener=fake_opener,
        )

        self.assertTrue(snapshot["configured"])
        self.assertTrue(snapshot["has_valid_profiles"])
        self.assertTrue(snapshot["public_data_only"])
        self.assertEqual(snapshot["total_solved"], 153)
        self.assertEqual(snapshot["difficulty_split"], {"easy": 61, "medium": 71, "hard": 21})
        self.assertEqual(len(snapshot["platforms"]), 2)
        self.assertEqual(snapshot["platforms"][0]["rating"], 1843)
        self.assertEqual(snapshot["platforms"][1]["rating"], 1620)
        self.assertEqual(snapshot["errors"], [])

        # Confirm explicit timeout & zero credential headers
        self.assertEqual(len(observed_requests), 3)
        for _url, hdrs, timeout in observed_requests:
            self.assertEqual(timeout, 4.5)
            lower_hdrs = {k.lower() for k in hdrs}
            self.assertNotIn("authorization", lower_hdrs)
            self.assertNotIn("cookie", lower_hdrs)

    def test_unreachable_or_invalid_profile_returns_clear_message_without_crashing(self):
        def failing_opener(req, timeout=None):
            if "leetcode.com/graphql" in req.full_url:
                raise TimeoutError("timed out")
            if "user.info" in req.full_url:
                return _MockResponse({"status": "OK", "result": [{"handle": "good_cf", "rating": 1410, "rank": "specialist"}]})
            return _MockResponse({"status": "OK", "result": []})

        snapshot = build_coding_profile_snapshot(
            {"leetcode": "bad user!", "codeforces": "good_cf"},
            opener=failing_opener,
        )
        self.assertTrue(snapshot["has_valid_profiles"])
        self.assertEqual(len(snapshot["errors"]), 1)
        self.assertEqual(snapshot["errors"][0]["status"], "invalid_username")

        snapshot_timeout = build_coding_profile_snapshot(
            {"leetcode": "valid_lc", "codeforces": "good_cf"},
            opener=failing_opener,
        )
        self.assertEqual(snapshot_timeout["platforms"][0]["status"], "unreachable")
        self.assertIn("unreachable", snapshot_timeout["platforms"][0]["error"].lower())
        self.assertTrue(snapshot_timeout["platforms"][1]["ok"])

        def not_found_opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"{}"))

        nf = fetch_platform_profile("leetcode", "missing_user_404", opener=not_found_opener)
        self.assertFalse(nf["ok"])
        self.assertEqual(nf["status"], "not_found")

    def test_cache_respects_configurable_ttl_and_force_refresh(self):
        calls = {"count": 0}
        clock_now = {"t": 100.0}

        def counted_opener(req, timeout=None):
            calls["count"] += 1
            return _MockResponse(
                {
                    "data": {
                        "matchedUser": {
                            "username": "cached_user",
                            "profile": {"ranking": 500},
                            "submitStatsGlobal": {"acSubmissionNum": [{"difficulty": "All", "count": 42}]},
                        },
                        "userContestRanking": {"rating": 1700},
                    }
                }
            )

        first = fetch_platform_profile(
            "leetcode",
            "cached_user",
            ttl_seconds=60,
            opener=counted_opener,
            now_fn=lambda: clock_now["t"],
        )
        self.assertFalse(first["cached"])
        self.assertEqual(calls["count"], 1)

        # Within TTL -> served from cache without network call
        clock_now["t"] = 130.0
        second = fetch_platform_profile(
            "leetcode",
            "cached_user",
            ttl_seconds=60,
            opener=counted_opener,
            now_fn=lambda: clock_now["t"],
        )
        self.assertTrue(second["cached"])
        self.assertEqual(calls["count"], 1)

        # After TTL expires -> re-fetches
        clock_now["t"] = 200.0
        third = fetch_platform_profile(
            "leetcode",
            "cached_user",
            ttl_seconds=60,
            opener=counted_opener,
            now_fn=lambda: clock_now["t"],
        )
        self.assertFalse(third["cached"])
        self.assertEqual(calls["count"], 2)

        # force_refresh bypasses active cache
        fourth = fetch_platform_profile(
            "leetcode",
            "cached_user",
            ttl_seconds=60,
            force_refresh=True,
            opener=counted_opener,
            now_fn=lambda: clock_now["t"],
        )
        self.assertFalse(fourth["cached"])
        self.assertEqual(calls["count"], 3)

    def test_sqlite_handles_roundtrip_and_app_wiring(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = str(Path(tmpdir) / "coding_handles.db")
            save_student_coding_handles(
                "student_42",
                leetcode_username="https://leetcode.com/u/alice_lc/",
                codeforces_username="@alice_cf",
                db_path=db_path,
            )
            loaded = get_student_coding_handles("student_42", db_path=db_path)
            self.assertEqual(loaded, {"leetcode": "alice_lc", "codeforces": "alice_cf"})

        config_src = (REPO_ROOT / "config.py").read_text(encoding="utf-8")
        auth_src = (REPO_ROOT / "routes" / "auth.py").read_text(encoding="utf-8")
        profile_tpl = (REPO_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")

        self.assertIn("CODING_PROFILE_CACHE_TTL_SECONDS", config_src)
        self.assertIn("CODING_PROFILE_REQUEST_TIMEOUT_SECONDS", config_src)
        self.assertIn('"/profile/coding-handles"', auth_src)
        self.assertIn('"/api/coding-profile/snapshot"', auth_src)
        self.assertIn("codingProfileSnapshotCard", profile_tpl)
        self.assertIn("no passwords or API tokens collected", profile_tpl)


if __name__ == "__main__":
    unittest.main()
