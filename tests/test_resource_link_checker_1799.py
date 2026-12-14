import io
import json
import os
import pathlib
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import yaml

from scripts.check_resource_links import (
    check_resource_links,
    check_single_url,
    extract_resource_urls,
    format_markdown_summary,
    is_url_ignored,
    load_ignore_patterns,
    main as cli_main,
)


class _DummyResponse:
    def __init__(self, status: int):
        self.status = status

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class ResourceLinkCheckerIssue1799Tests(unittest.TestCase):
    def test_extracts_urls_from_real_data_files_and_skips_schemas(self):
        urls = extract_resource_urls()
        self.assertGreater(len(urls), 50)
        self.assertIn("https://docs.python.org/3/tutorial/", urls)
        for url, sources in urls.items():
            self.assertTrue(url.startswith(("http://", "https://")))
            for src in sources:
                self.assertNotIn("schemas", pathlib.Path(src).parts)

    def test_ignore_patterns_support_comments_exact_and_glob_matches(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            ignore_path = pathlib.Path(tmpdir) / ".link-check-ignore"
            ignore_path.write_text(
                "# Comment line\n\nhttps://blocked.example.com/page\nhttps://*.gated.test/*\n",
                encoding="utf-8",
            )
            patterns = load_ignore_patterns(ignore_path, extra_ignores=["https://cli.skip/*"])
            self.assertEqual(len(patterns), 3)
            self.assertTrue(is_url_ignored("https://blocked.example.com/page", patterns))
            self.assertTrue(is_url_ignored("https://docs.gated.test/guide", patterns))
            self.assertTrue(is_url_ignored("https://cli.skip/item", patterns))
            self.assertFalse(is_url_ignored("https://docs.python.org/3/", patterns))

    def test_retries_and_head_fallback_to_get(self):
        calls = []

        def flaky_opener(req, timeout=10.0):
            calls.append((req.get_method(), req.full_url))
            if len(calls) == 1:
                raise urllib.error.URLError("temporary DNS failure")
            if req.get_method() == "HEAD":
                return _DummyResponse(405)
            return _DummyResponse(200)

        sleeps = []
        res = check_single_url(
            "https://example.org/resource",
            sources=["data/learning_resources.json"],
            retries=2,
            backoff_seconds=0.1,
            opener=flaky_opener,
            sleep_fn=sleeps.append,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["status_code"], 200)
        self.assertEqual(res["attempts"], 2)
        self.assertEqual(sleeps, [0.1])
        self.assertEqual(calls[0][0], "HEAD")
        self.assertEqual(calls[-1][0], "GET")

    def test_non_200_broken_vs_temporary_network_errors_and_job_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            data_dir = tmp / "data"
            data_dir.mkdir()
            (data_dir / "resources.json").write_text(
                json.dumps(
                    {
                        "links": [
                            {"url": "https://ok.example.com"},
                            {"url": "https://missing.example.com/404"},
                            {"url": "https://timeout.example.com/slow"},
                            {"url": "https://ignored.example.com/skip"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            ignore_file = tmp / ".link-check-ignore"
            ignore_file.write_text("https://ignored.example.com/skip\n", encoding="utf-8")

            def mocked_opener(req, timeout=10.0):
                u = req.full_url
                if "ok.example.com" in u:
                    return _DummyResponse(200)
                if "missing.example.com" in u:
                    raise urllib.error.HTTPError(u, 404, "Not Found", io.StringIO(""), None)
                raise urllib.error.URLError("timed out")

            report = check_resource_links(
                data_dir=data_dir,
                ignore_file=ignore_file,
                retries=1,
                backoff_seconds=0.0,
                opener=mocked_opener,
            )

            self.assertEqual(report["total_urls"], 4)
            self.assertEqual(report["ignored_count"], 1)
            self.assertEqual(report["healthy_count"], 1)
            self.assertEqual(report["broken_count"], 1)
            self.assertEqual(report["network_error_count"], 1)

            md = format_markdown_summary(report)
            self.assertIn("### Broken Links", md)
            self.assertIn("https://missing.example.com/404", md)
            self.assertIn("HTTP 404 (Not Found)", md)
            self.assertIn("### Temporary Network Errors (Non-Fatal)", md)
            self.assertIn("https://timeout.example.com/slow", md)

    def test_cli_does_not_fail_on_temporary_network_error_unless_strict(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            data_dir = tmp / "data"
            data_dir.mkdir()
            (data_dir / "temp.json").write_text(
                json.dumps({"url": "https://flaky.example.com"}),
                encoding="utf-8",
            )
            summary_path = tmp / "step_summary.md"

            def timeout_opener(req, timeout=10.0):
                raise urllib.error.URLError("temporary network outage")

            with patch("scripts.check_resource_links.urllib.request.urlopen", side_effect=timeout_opener):
                with patch("scripts.check_resource_links.time.sleep"):
                    with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary_path)}):
                        rc_default = cli_main(["--data-dir", str(data_dir), "--retries", "1"])
                        rc_strict = cli_main(["--data-dir", str(data_dir), "--retries", "1", "--strict"])

            self.assertEqual(rc_default, 0)
            self.assertEqual(rc_strict, 1)
            self.assertIn("Temporary Network Errors", summary_path.read_text(encoding="utf-8"))

    def test_ci_workflow_and_docs_present(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        wf_path = root / ".github" / "workflows" / "resource-link-check.yml"
        wf = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        # PyYAML parses unquoted `on:` key as True or "on"
        on_cfg = wf.get("on") if "on" in wf else wf.get(True)
        self.assertIn("schedule", on_cfg)
        self.assertIn("pull_request", on_cfg)
        self.assertIn("data/**/*.json", on_cfg["pull_request"]["paths"])

        contrib = (root / "CONTRIBUTING.md").read_text(encoding="utf-8")
        self.assertIn("scripts/check_resource_links.py", contrib)
        self.assertIn(".link-check-ignore", contrib)


if __name__ == "__main__":
    unittest.main()
