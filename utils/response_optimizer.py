"""
utils/response_optimizer.py
HTTP Response Compression, Static Asset Versioning, and Cache Policy Enforcement (#857).

Key Capabilities:
1. Static Asset Versioning:
   - Computes deterministic SHA-256 hash suffixes for static assets.
   - Automatically injects '?v=<hash>' into url_for('static', ...) via @app.url_defaults.
   - Automatically updates version tags whenever static file contents or mtime change.
2. Long-Lived Static Asset Caching:
   - Versioned static assets (?v=...) receive 'public, max-age=31536000, immutable'.
   - Unversioned static assets receive 'public, max-age=86400'.
   - Service worker scripts (/sw.js) explicitly retain 'no-cache, no-store, must-revalidate'.
3. Privacy & Personal Data Cache Protection:
   - Authenticated sessions, HTML views, and user data routes receive 'private, no-cache, no-store, must-revalidate'
     to ensure private personal data is never cached by shared intermediate proxies or CDN caches.
4. Gzip / Brotli Response Compression:
   - Text, CSS, JavaScript, JSON, SVG, and XML responses are compressed using brotli (when installed and accepted) or gzip
     when the client sends Accept-Encoding: gzip or br.
   - Minimum size threshold (default 500 bytes) avoids compression overhead on tiny payloads.
   - Sets 'Content-Encoding: br' or 'gzip' and properly adds 'Vary: Accept-Encoding'.
"""

import email.utils
import gzip
import hashlib
import logging
import os
import re
import time
from datetime import timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Sequence, Set, Tuple, Union

try:
    import brotli  # type: ignore[import-not-found]
except ImportError:
    try:
        import brotlicffi as brotli  # type: ignore[import-not-found,no-redef]
    except ImportError:
        brotli = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

COMPRESSIBLE_MIMETYPES = frozenset({
    "text/html",
    "text/css",
    "text/plain",
    "text/xml",
    "text/javascript",
    "application/javascript",
    "application/x-javascript",
    "application/json",
    "application/xml",
    "application/ld+json",
    "image/svg+xml",
})

_STATIC_HASH_CACHE: Dict[str, Tuple[float, str]] = {}


def get_static_file_version(filename: str, static_folder: Optional[str] = None) -> str:
    """
    Computes a content hash version for a static file based on its mtime and content.
    Returns an 8-character hex string. Caches in-memory to prevent repeated disk I/O.
    If the file is modified on disk, mtime changes and the hash is automatically recomputed.
    """
    if not filename:
        return ""
    folder = Path(static_folder) if static_folder else Path("static")
    file_path = folder / filename.lstrip("/\\")

    try:
        stat_result = file_path.stat()
        mtime = stat_result.st_mtime
    except (OSError, FileNotFoundError):
        return ""

    cached = _STATIC_HASH_CACHE.get(filename)
    if cached and cached[0] == mtime:
        return cached[1]

    try:
        with open(file_path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()[:8]
        _STATIC_HASH_CACHE[filename] = (mtime, digest)
        return digest
    except (OSError, PermissionError):
        return ""


def clear_static_cache() -> None:
    """Clears the in-memory static file version cache (useful in tests or asset updates)."""
    _STATIC_HASH_CACHE.clear()


def is_compressible_type(content_type: str) -> bool:
    """Checks whether the given MIME content type is eligible for gzip compression."""
    if not content_type:
        return False
    base_type = content_type.split(";")[0].strip().lower()
    return base_type in COMPRESSIBLE_MIMETYPES or base_type.startswith("text/")


_HASHED_FILENAME_RE = re.compile(r"\.[0-9a-f]{8,}\.[a-z0-9]+$", re.IGNORECASE)


def _parse_accepted_encodings(header_value: str) -> Set[str]:
    """Parses HTTP Accept-Encoding tokens while ignoring explicitly disabled (q=0) encodings."""
    accepted: Set[str] = set()
    for part in (header_value or "").split(","):
        segments = [seg.strip().lower() for seg in part.split(";") if seg.strip()]
        if not segments:
            continue
        encoding = segments[0]
        disabled = False
        for param in segments[1:]:
            if param.startswith("q="):
                try:
                    if float(param[2:]) <= 0.0:
                        disabled = True
                except ValueError:
                    pass
        if not disabled:
            accepted.add(encoding)
    return accepted


def compress_response(
    response: Any,
    request: Any,
    min_size: int = 500,
    enabled: bool = True,
) -> Any:
    """
    Compresses HTTP response payload with Brotli (br) or Gzip when supported by client and eligible.
    """
    if not enabled:
        return response

    # Skip event streams
    if getattr(response, "mimetype", "") == "text/event-stream":
        return response

    # Werkzeug send_file responses set direct_passthrough; disable to read bytes for compression
    if getattr(response, "direct_passthrough", False):
        response.direct_passthrough = False

    # Only compress successful 2xx responses
    status_code = getattr(response, "status_code", 200)
    if not (200 <= status_code < 300):
        return response

    # Skip already-compressed responses
    if "Content-Encoding" in response.headers:
        return response

    # Check client Accept-Encoding
    accept_header = request.headers.get("Accept-Encoding", "") if request else ""
    accepted = _parse_accepted_encodings(accept_header)
    wants_br = "br" in accepted and brotli is not None
    wants_gzip = "gzip" in accepted
    if not wants_br and not wants_gzip:
        return response

    # Check Content-Type eligibility
    content_type = response.headers.get("Content-Type", "")
    if not is_compressible_type(content_type):
        return response

    # Check size threshold
    try:
        data = response.get_data()
    except Exception:
        return response

    if not data or len(data) < min_size:
        return response

    chosen_encoding: Optional[str] = None
    compressed: Optional[bytes] = None
    if wants_br:
        try:
            compressed = brotli.compress(data, quality=4)
            chosen_encoding = "br"
        except Exception as exc:
            logger.warning("Brotli compression failed: %s; falling back if possible.", exc)
            compressed = None

    if compressed is None and wants_gzip:
        try:
            compressed = gzip.compress(data, compresslevel=6)
            chosen_encoding = "gzip"
        except Exception as exc:
            logger.warning("Gzip compression failed: %s; serving uncompressed response.", exc)
            return response

    if compressed is not None and chosen_encoding and len(compressed) < len(data):
        response.set_data(compressed)
        response.headers["Content-Encoding"] = chosen_encoding
        response.headers["Content-Length"] = str(len(compressed))

    # Add Vary header for cache correctness
    vary = response.headers.get("Vary")
    if not vary:
        response.headers["Vary"] = "Accept-Encoding"
    elif "Accept-Encoding" not in vary:
        response.headers["Vary"] = f"{vary}, Accept-Encoding"

    return response


def apply_cache_headers(
    response: Any,
    request: Any,
    is_authenticated: bool = False,
    max_age_versioned: int = 31536000,
    max_age_default: int = 86400,
) -> Any:
    """
    Applies caching directives:
    - Long-lived immutable caching for versioned (?v=...) or content-hashed static assets.
    - Default caching for unversioned static assets.
    - Explicit 'no-cache, no-store' for service worker scripts.
    - Strict 'private, no-cache, no-store' for authenticated sessions, HTML pages, and API routes
      so shared caches do not store HTML responses.
    """
    path = request.path if request else ""

    # Service worker scripts and web manifests must never be cached long-term
    if path.endswith("sw.js") or path == "/manifest.json":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        return response

    # Static assets
    if path.startswith("/static/"):
        args = getattr(request, "args", None) or {}
        is_versioned = ("v" in args) or bool(_HASHED_FILENAME_RE.search(path))
        if is_versioned:
            response.headers["Cache-Control"] = f"public, max-age={max_age_versioned}, immutable"
        else:
            response.headers["Cache-Control"] = f"public, max-age={max_age_default}"
        return response

    # Personal data, authenticated sessions, or dynamic HTML/API pages
    content_type = response.headers.get("Content-Type", "").lower()
    if is_authenticated:
        response.headers["Cache-Control"] = "private, no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        _add_vary_cookie(response)
        return response

    existing_cc = (response.headers.get("Cache-Control") or "").lower()
    has_validators = "ETag" in response.headers or "Last-Modified" in response.headers
    if "public" in existing_cc and has_validators:
        return response

    if "text/html" in content_type or path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    if "Cache-Control" not in response.headers:
        response.headers["Cache-Control"] = "private, no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    return response


STATIC_DATA_CACHE_CONTROL = "public, max-age=300, must-revalidate"
PRIVATE_NO_STORE_CACHE_CONTROL = "private, no-cache, no-store, must-revalidate"
_PROCESS_START_EPOCH = int(time.time())


def _add_vary_cookie(response: Any) -> None:
    vary = response.headers.get("Vary", "")
    parts = [p.strip() for p in vary.split(",") if p.strip()]
    if not any(p.lower() == "cookie" for p in parts):
        parts.append("Cookie")
        response.headers["Vary"] = ", ".join(parts)


def _iter_stat_targets(source_paths: Sequence[Union[str, Path]]) -> Tuple[Tuple[str, int, int], ...]:
    records = []
    for raw in source_paths:
        if not raw:
            continue
        p = Path(raw)
        if not p.exists():
            continue
        if p.is_file():
            st = p.stat()
            records.append((p.as_posix(), int(st.st_size), int(st.st_mtime_ns)))
        elif p.is_dir():
            for child in sorted(p.iterdir()):
                if child.is_file():
                    st = child.stat()
                    records.append((child.as_posix(), int(st.st_size), int(st.st_mtime_ns)))
    return tuple(records)


def compute_conditional_validators(
    source_paths: Sequence[Union[str, Path]],
    cache_key: str = "",
    extra_fingerprint: str = "",
) -> Tuple[str, str, int]:
    """
    Compute deterministic `(etag, last_modified_http, last_modified_ts)` from static
    data/template file stats without reading or rendering the page body (#2314).
    """
    records = _iter_stat_targets(source_paths)
    hasher = hashlib.sha256()
    hasher.update(str(cache_key or "").encode("utf-8"))
    if extra_fingerprint:
        hasher.update(b"|")
        hasher.update(str(extra_fingerprint).encode("utf-8"))

    max_mtime_ns = 0
    for path_str, size, mtime_ns in records:
        hasher.update(f"|{path_str}:{size}:{mtime_ns}".encode("utf-8"))
        if mtime_ns > max_mtime_ns:
            max_mtime_ns = mtime_ns

    etag = f'W/"{hasher.hexdigest()[:24]}"'
    last_modified_ts = int(max_mtime_ns // 1_000_000_000) if max_mtime_ns > 0 else _PROCESS_START_EPOCH
    last_modified_http = email.utils.formatdate(last_modified_ts, usegmt=True)
    return etag, last_modified_http, last_modified_ts


def _normalize_etag(raw: str) -> str:
    val = (raw or "").strip()
    if val.startswith(("W/", "w/")):
        val = val[2:].strip()
    return val


def matches_if_none_match(header_value: Optional[str], current_etag: str) -> bool:
    """RFC 9110 weak comparison matching for `If-None-Match`."""
    if not header_value or not current_etag:
        return False
    cleaned = header_value.strip()
    if cleaned == "*":
        return True
    target = _normalize_etag(current_etag)
    if not target:
        return False
    return any(_normalize_etag(part) == target for part in cleaned.split(","))


def matches_if_modified_since(header_value: Optional[str], last_modified_ts: int) -> bool:
    """Return True when resource `last_modified_ts` is not newer than `If-Modified-Since`."""
    if not header_value:
        return False
    try:
        dt = email.utils.parsedate_to_datetime(header_value.strip())
    except (TypeError, ValueError):
        return False
    if dt is None:
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    ims_ts = int(dt.timestamp())
    return int(last_modified_ts) <= ims_ts


def _get_header(request: Any, name: str) -> Optional[str]:
    headers = getattr(request, "headers", None)
    if not headers:
        return None
    if hasattr(headers, "get"):
        val = headers.get(name)
        if val is not None:
            return val
        lower = name.lower()
        for k, v in headers.items():
            if str(k).lower() == lower:
                return v
    return None


def is_conditional_cache_hit(request: Any, etag: str, last_modified_ts: int) -> bool:
    """Evaluate `If-None-Match` / `If-Modified-Since` on GET/HEAD requests."""
    method = str(getattr(request, "method", "GET") or "GET").upper()
    if method not in ("GET", "HEAD"):
        return False

    if_none_match = _get_header(request, "If-None-Match")
    if if_none_match is not None and str(if_none_match).strip() != "":
        return matches_if_none_match(str(if_none_match), etag)

    if_modified_since = _get_header(request, "If-Modified-Since")
    if if_modified_since is not None and str(if_modified_since).strip() != "":
        return matches_if_modified_since(str(if_modified_since), last_modified_ts)

    return False


def attach_conditional_cache_headers(
    response: Any,
    etag: str,
    last_modified_http: str,
    is_user_specific: bool = False,
    public_cache_control: str = STATIC_DATA_CACHE_CONTROL,
) -> Any:
    """
    Attach ETag and Last-Modified headers cleanly, while enforcing strict private
    non-shared Cache-Control whenever `is_user_specific` is True (#2314).
    """
    if is_user_specific:
        response.headers["Cache-Control"] = PRIVATE_NO_STORE_CACHE_CONTROL
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        _add_vary_cookie(response)
        return response

    response.headers["ETag"] = etag
    response.headers["Last-Modified"] = last_modified_http
    response.headers["Cache-Control"] = public_cache_control
    return response


def serve_with_conditional_cache(
    request: Any,
    source_paths: Sequence[Union[str, Path]],
    builder_fn: Callable[[], Any],
    cache_key: str = "",
    extra_fingerprint: str = "",
    is_user_specific: bool = False,
    public_cache_control: str = STATIC_DATA_CACHE_CONTROL,
    response_factory: Optional[Callable[[bytes, int], Any]] = None,
) -> Any:
    """
    Short-circuit matching `If-None-Match` or `If-Modified-Since` requests with HTTP 304
    WITHOUT invoking `builder_fn` / template rendering for static data pages, and guarantee
    user-specific views are never cached by shared caches (#2314).
    """
    etag, last_modified_http, last_modified_ts = compute_conditional_validators(
        source_paths=source_paths,
        cache_key=cache_key,
        extra_fingerprint=extra_fingerprint,
    )

    if not is_user_specific and is_conditional_cache_hit(request, etag, last_modified_ts):
        if response_factory is not None:
            resp304 = response_factory(b"", 304)
        else:
            from flask import Response

            resp304 = Response(b"", status=304)
        return attach_conditional_cache_headers(
            resp304,
            etag=etag,
            last_modified_http=last_modified_http,
            is_user_specific=False,
            public_cache_control=public_cache_control,
        )

    built = builder_fn()
    if response_factory is not None and not hasattr(built, "headers"):
        resp = response_factory(built, 200)
    elif hasattr(built, "headers") and hasattr(built, "status_code"):
        resp = built
    else:
        from flask import make_response

        resp = make_response(built)

    if 200 <= int(getattr(resp, "status_code", 200)) < 300:
        attach_conditional_cache_headers(
            resp,
            etag=etag,
            last_modified_http=last_modified_http,
            is_user_specific=is_user_specific,
            public_cache_control=public_cache_control,
        )
    elif is_user_specific:
        resp.headers["Cache-Control"] = PRIVATE_NO_STORE_CACHE_CONTROL
        resp.headers["Pragma"] = "no-cache"
        resp.headers["Expires"] = "0"
    return resp
