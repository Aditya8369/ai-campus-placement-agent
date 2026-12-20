"""
Tests for Issue #2314: Conditional HTTP Caching (ETag & Last-Modified),
Pre-Render 304 Short-Circuiting, and Shared-Cache Protection for User-Specific Pages.
"""

import email.utils
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if "dotenv" not in sys.modules:
    try:
        import dotenv  # noqa: F401
    except ImportError:
        _mod = types.ModuleType("dotenv")
        _mod.load_dotenv = lambda *a, **k: False
        sys.modules["dotenv"] = _mod

from utils.response_optimizer import (  # noqa: E402
    STATIC_DATA_CACHE_CONTROL,
    apply_cache_headers,
    compute_conditional_validators,
    serve_with_conditional_cache,
)

try:
    import flask as _flask  # noqa: F401
    from app import app as flask_app

    _HAS_FLASK_APP = True
except (ImportError, SyntaxError):
    flask_app = None
    _HAS_FLASK_APP = False


class _FakeHeaders(dict):
    pass


class _FakeResponse:
    def __init__(self, body: bytes = b"", status_code: int = 200, content_type: str = "text/html; charset=utf-8"):
        self._body = body
        self.status_code = status_code
        self.mimetype = content_type.split(";")[0].strip().lower()
        self.direct_passthrough = False
        self.headers = _FakeHeaders({"Content-Type": content_type})

    def get_data(self) -> bytes:
        return self._body


class _FakeRequest:
    def __init__(self, path: str, headers=None, method: str = "GET"):
        self.path = path
        self.method = method
        self.args = {}
        self.headers = headers or {}


class TestHttpConditionalCaching2314(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.data_file = self.tmp_path / "companies.json"
        self.tpl_file = self.tmp_path / "companies.html"
        self.data_file.write_text('{"Google": {"tier": "Tier-1"}}', encoding="utf-8")
        self.tpl_file.write_text("<html><body>Google</body></html>", encoding="utf-8")
        fixed_ts = 1766000000
        os.utime(self.data_file, (fixed_ts, fixed_ts))
        os.utime(self.tpl_file, (fixed_ts, fixed_ts))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_200_and_304_if_none_match_and_if_modified_since_without_rendering(self) -> None:
        render_calls = []

        def builder():
            render_calls.append(1)
            return _FakeResponse(b"<html><body>Companies Directory</body></html>", 200)

        def resp_factory(body: bytes, status: int):
            return _FakeResponse(body, status)

        # 1. Initial 200 request renders once and returns ETag + Last-Modified + public Cache-Control
        req_200 = _FakeRequest("/companies")
        res_200 = serve_with_conditional_cache(
            req_200,
            source_paths=[self.data_file, self.tpl_file],
            builder_fn=builder,
            cache_key="companies:all",
            is_user_specific=False,
            response_factory=resp_factory,
        )
        apply_cache_headers(res_200, req_200, is_authenticated=False)

        self.assertEqual(res_200.status_code, 200)
        self.assertEqual(len(render_calls), 1)
        etag = res_200.headers.get("ETag")
        last_mod = res_200.headers.get("Last-Modified")
        self.assertTrue(etag and etag.startswith('W/"'))
        self.assertTrue(last_mod)
        self.assertEqual(res_200.headers.get("Cache-Control"), STATIC_DATA_CACHE_CONTROL)

        # 2. Matching If-None-Match returns 304 WITHOUT invoking builder
        req_inm = _FakeRequest("/companies", headers={"If-None-Match": etag})
        res_304_inm = serve_with_conditional_cache(
            req_inm,
            source_paths=[self.data_file, self.tpl_file],
            builder_fn=builder,
            cache_key="companies:all",
            is_user_specific=False,
            response_factory=resp_factory,
        )
        self.assertEqual(res_304_inm.status_code, 304)
        self.assertEqual(len(render_calls), 1)  # Builder was NOT called again
        self.assertEqual(res_304_inm.headers.get("ETag"), etag)
        self.assertEqual(res_304_inm.headers.get("Last-Modified"), last_mod)

        # 3. Matching If-Modified-Since returns 304 WITHOUT invoking builder
        req_ims = _FakeRequest("/companies", headers={"If-Modified-Since": last_mod})
        res_304_ims = serve_with_conditional_cache(
            req_ims,
            source_paths=[self.data_file, self.tpl_file],
            builder_fn=builder,
            cache_key="companies:all",
            is_user_specific=False,
            response_factory=resp_factory,
        )
        self.assertEqual(res_304_ims.status_code, 304)
        self.assertEqual(len(render_calls), 1)

        # 4. Updating underlying dataset changes ETag/Last-Modified and triggers fresh 200 render
        new_ts = 1766000500
        self.data_file.write_text('{"Google": {"tier": "Tier-1"}, "Stripe": {"tier": "Tier-1"}}', encoding="utf-8")
        os.utime(self.data_file, (new_ts, new_ts))

        req_stale = _FakeRequest("/companies", headers={"If-None-Match": etag})
        res_200_refresh = serve_with_conditional_cache(
            req_stale,
            source_paths=[self.data_file, self.tpl_file],
            builder_fn=builder,
            cache_key="companies:all",
            is_user_specific=False,
            response_factory=resp_factory,
        )
        self.assertEqual(res_200_refresh.status_code, 200)
        self.assertEqual(len(render_calls), 2)
        self.assertNotEqual(res_200_refresh.headers.get("ETag"), etag)

        # Older If-Modified-Since also produces 200 (not 304) after update
        old_http_date = email.utils.formatdate(1766000100, usegmt=True)
        req_old_ims = _FakeRequest("/companies", headers={"If-Modified-Since": old_http_date})
        res_200_ims = serve_with_conditional_cache(
            req_old_ims,
            source_paths=[self.data_file, self.tpl_file],
            builder_fn=builder,
            cache_key="companies:all",
            is_user_specific=False,
            response_factory=resp_factory,
        )
        self.assertEqual(res_200_ims.status_code, 200)
        self.assertEqual(len(render_calls), 3)

    def test_user_specific_pages_are_never_cached_by_shared_caches(self) -> None:
        etag, _, _ = compute_conditional_validators([self.data_file], cache_key="companies:user")
        req = _FakeRequest("/companies", headers={"If-None-Match": etag})

        def builder():
            return _FakeResponse(b"<html><body>Hello Authenticated Student</body></html>", 200)

        def resp_factory(body: bytes, status: int):
            return _FakeResponse(body, status)

        res = serve_with_conditional_cache(
            req,
            source_paths=[self.data_file],
            builder_fn=builder,
            cache_key="companies:user",
            is_user_specific=True,
            response_factory=resp_factory,
        )
        apply_cache_headers(res, req, is_authenticated=True)

        self.assertEqual(res.status_code, 200)
        cc = res.headers.get("Cache-Control", "").lower()
        self.assertIn("private", cc)
        self.assertIn("no-store", cc)
        self.assertIn("no-cache", cc)
        self.assertNotIn("public", cc)
        self.assertIn("Cookie", res.headers.get("Vary", ""))
        self.assertEqual(res.headers.get("Pragma"), "no-cache")
        self.assertEqual(res.headers.get("Expires"), "0")

    def test_company_and_resource_routes_use_conditional_caching(self) -> None:
        jobs_py = (REPO_ROOT / "routes" / "jobs.py").read_text(encoding="utf-8")
        interview_py = (REPO_ROOT / "routes" / "interview.py").read_text(encoding="utf-8")
        glossary_py = (REPO_ROOT / "blueprints" / "tech_glossary.py").read_text(encoding="utf-8")

        for src in (jobs_py, interview_py, glossary_py):
            self.assertIn("serve_with_conditional_cache", src)
        self.assertIn('"/api/company/<company_name>"', jobs_py)
        self.assertIn('"/companies"', jobs_py)
        self.assertIn('"/aptitude/formulas"', interview_py)
        self.assertIn('"/tech-glossary"', glossary_py)

    @unittest.skipUnless(_HAS_FLASK_APP, "Flask runtime not installed in system Python")
    def test_live_flask_200_and_304_company_and_formula_routes(self) -> None:
        flask_app.config["TESTING"] = True
        with flask_app.test_client() as client:
            for path in ("/api/company/Google", "/aptitude/formulas", "/tech-glossary"):
                r1 = client.get(path)
                self.assertEqual(r1.status_code, 200)
                etag = r1.headers.get("ETag")
                last_mod = r1.headers.get("Last-Modified")
                self.assertTrue(etag and last_mod)

                r2 = client.get(path, headers={"If-None-Match": etag})
                self.assertEqual(r2.status_code, 304)

                r3 = client.get(path, headers={"If-Modified-Since": last_mod})
                self.assertEqual(r3.status_code, 304)


if __name__ == "__main__":
    unittest.main()
