import gzip
import pathlib
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import utils.response_optimizer as opt
from utils.response_optimizer import (
    apply_cache_headers,
    compress_response,
    get_static_file_version,
)


class _FakeHeaders(dict):
    pass


class _FakeResponse:
    def __init__(self, body: bytes, content_type: str, status_code: int = 200):
        self._body = body
        self.status_code = status_code
        self.mimetype = content_type.split(";")[0].strip().lower()
        self.direct_passthrough = False
        self.headers = _FakeHeaders({"Content-Type": content_type})

    def get_data(self) -> bytes:
        return self._body

    def set_data(self, payload: bytes) -> None:
        self._body = payload


class _FakeRequest:
    def __init__(self, path: str, args=None, accept_encoding: str = ""):
        self.path = path
        self.args = args or {}
        self.headers = {"Accept-Encoding": accept_encoding}


class ResponseCompressionAndCacheIssue1798Tests(unittest.TestCase):
    def test_static_css_js_compressed_and_cached_with_version_or_hash(self):
        payload = ("body { margin: 0; padding: 8px; }\n" * 40).encode("utf-8")
        res = _FakeResponse(payload, "text/css; charset=utf-8")
        req = _FakeRequest("/static/css/style.css", args={"v": "a1b2c3d4"}, accept_encoding="gzip, deflate")

        apply_cache_headers(res, req, is_authenticated=False)
        compress_response(res, req, min_size=500)

        self.assertIn("public", res.headers["Cache-Control"])
        self.assertIn("max-age=31536000", res.headers["Cache-Control"])
        self.assertIn("immutable", res.headers["Cache-Control"])
        self.assertEqual(res.headers.get("Content-Encoding"), "gzip")
        self.assertIn("Accept-Encoding", res.headers.get("Vary", ""))
        self.assertEqual(gzip.decompress(res.get_data()), payload)

        # Content-hashed filename without ?v= also receives immutable cache
        hashed_res = _FakeResponse(payload, "application/javascript")
        hashed_req = _FakeRequest("/static/js/app.1234abcd.js", accept_encoding="gzip")
        apply_cache_headers(hashed_res, hashed_req, is_authenticated=False)
        compress_response(hashed_res, hashed_req, min_size=500)
        self.assertIn("immutable", hashed_res.headers["Cache-Control"])
        self.assertEqual(hashed_res.headers.get("Content-Encoding"), "gzip")

    def test_html_response_not_cached_by_shared_caches(self):
        html_body = ("<html><body><h1>Placement Prep</h1><p>Content</p></body></html>\n" * 20).encode("utf-8")
        res = _FakeResponse(html_body, "text/html; charset=utf-8")
        req = _FakeRequest("/", accept_encoding="gzip")

        apply_cache_headers(res, req, is_authenticated=False)
        compress_response(res, req, min_size=500)

        cc = res.headers["Cache-Control"].lower()
        self.assertIn("private", cc)
        self.assertIn("no-store", cc)
        self.assertIn("no-cache", cc)
        self.assertNotIn("public", cc)
        self.assertEqual(res.headers.get("Pragma"), "no-cache")
        self.assertEqual(res.headers.get("Expires"), "0")
        self.assertEqual(res.headers.get("Content-Encoding"), "gzip")
        self.assertIn("Accept-Encoding", res.headers.get("Vary", ""))

    def test_brotli_encoding_and_q_zero_respect(self):
        js_body = ("const x = 'campus-prep';\n" * 50).encode("utf-8")
        fake_brotli = SimpleNamespace(compress=lambda data, quality=4: b"BR:" + data[:30])

        with patch.object(opt, "brotli", fake_brotli):
            req_br = _FakeRequest("/static/js/app.js", accept_encoding="gzip, br")
            res_br = _FakeResponse(js_body, "application/javascript")
            compress_response(res_br, req_br, min_size=500)
            self.assertEqual(res_br.headers.get("Content-Encoding"), "br")
            self.assertIn("Accept-Encoding", res_br.headers.get("Vary", ""))

            # Explicit q=0 disables brotli and falls back cleanly to gzip
            req_q0 = _FakeRequest("/static/js/app.js", accept_encoding="br;q=0, gzip;q=0.9")
            res_q0 = _FakeResponse(js_body, "application/javascript")
            compress_response(res_q0, req_q0, min_size=500)
            self.assertEqual(res_q0.headers.get("Content-Encoding"), "gzip")

    def test_static_version_hash_and_app_wiring(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        css_ver = get_static_file_version("css/style.css", static_folder=str(root / "static"))
        self.assertEqual(len(css_ver), 8)

        routes_init = (root / "routes" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("add_static_version", routes_init)
        self.assertIn("apply_cache_headers", routes_init)
        self.assertIn("compress_response", routes_init)

        base_tpl = (root / "templates" / "base.html").read_text(encoding="utf-8")
        self.assertIn("url_for('static', filename='css/style.css')", base_tpl)


if __name__ == "__main__":
    unittest.main()
