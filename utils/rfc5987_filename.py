"""
RFC 5987 Non-ASCII Export Filename Helper (utils/rfc5987_filename.py)
=====================================================================
Generates safe `Content-Disposition` headers supporting both an ASCII
fallback `filename="..."` and a UTF-8 percent-encoded `filename*=UTF-8''...`
parameter so report exports work reliably with non-ASCII student/company
names across all browsers (#1589).
"""

import os
import re
import unicodedata
import urllib.parse
from typing import Any, Dict


def build_ascii_fallback(filename: str, default_stem: str = "report") -> str:
    """
    Produces a safe ASCII-only fallback filename by transliterating Unicode
    characters and stripping control characters or path separators.
    """
    raw = (filename or "").replace("\\", "/").split("/")[-1].strip()
    no_ctrl = "".join(ch for ch in raw if ord(ch) >= 32 and ch != "\x7f")
    stem, ext = os.path.splitext(no_ctrl)

    ascii_stem = (
        unicodedata.normalize("NFKD", stem)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    ascii_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", ascii_stem).strip("._-")
    if not ascii_stem:
        ascii_stem = default_stem

    safe_ext = re.sub(r"[^A-Za-z0-9.]", "", ext).lower()
    return f"{ascii_stem}{safe_ext}"


def build_utf8_filename(filename: str, default_stem: str = "report") -> str:
    """
    Cleans a Unicode filename for UTF-8 `filename*` encoding while preserving
    non-ASCII letters and removing control characters and path separators.
    """
    raw = (filename or "").replace("\\", "/").split("/")[-1].strip()
    no_ctrl = "".join(ch for ch in raw if ord(ch) >= 32 and ch != "\x7f")
    no_sep = re.sub(r'[<>:"/\\|?*]+', "_", no_ctrl).strip()
    return no_sep or default_stem


def build_content_disposition(
    filename: str,
    disposition: str = "attachment",
    default_stem: str = "report",
) -> Dict[str, str]:
    """
    Returns both the formatted `Content-Disposition` header value and its
    component filenames (`ascii_fallback`, `utf8_filename`).
    """
    ascii_name = build_ascii_fallback(filename, default_stem=default_stem)
    utf8_name = build_utf8_filename(filename, default_stem=default_stem)
    encoded_utf8 = urllib.parse.quote(utf8_name, safe="")

    header_value = f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded_utf8}'
    return {
        "header": header_value,
        "ascii_fallback": ascii_name,
        "utf8_filename": utf8_name,
        "encoded_utf8": encoded_utf8,
    }


def apply_non_ascii_download_headers(
    response: Any,
    filename: str,
    content_type: str = "application/octet-stream",
) -> Any:
    """Applies RFC 5987 Content-Disposition and nosniff headers to a Flask response."""
    cd = build_content_disposition(filename)
    response.headers["Content-Type"] = content_type
    response.headers["Content-Disposition"] = cd["header"]
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
