"""
Explicit Cross-Origin Resource Sharing (CORS) Policy Helper (#1947).

Enforces default same-origin-only behaviour and emits CORS headers strictly on
API routes for origins explicitly matched against ``CORS_ALLOWED_ORIGINS`` or
the request's own origin.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional
from urllib.parse import urlsplit


DEFAULT_CORS_ALLOW_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
DEFAULT_CORS_ALLOW_HEADERS = (
    "Content-Type, Authorization, X-CSRFToken, X-Requested-With, X-Request-ID"
)
DEFAULT_CORS_EXPOSE_HEADERS = "X-Request-ID"
DEFAULT_CORS_MAX_AGE = "600"

_CORS_HEADER_NAMES = (
    "Access-Control-Allow-Origin",
    "Access-Control-Allow-Methods",
    "Access-Control-Allow-Headers",
    "Access-Control-Allow-Credentials",
    "Access-Control-Expose-Headers",
    "Access-Control-Max-Age",
)


def is_api_route(path: Optional[str]) -> bool:
    """Return True when the request path targets an API endpoint."""
    cleaned = (path or "").strip()
    return cleaned == "/api" or cleaned.startswith("/api/")


def normalize_origin(origin: Optional[str]) -> Optional[str]:
    """Normalize an HTTP/HTTPS origin string to ``scheme://host[:port]``.

    Returns ``None`` for missing, non-HTTP(S), credentialed, path-bearing, or
    opaque (e.g. ``null``) origins.
    """
    if not origin or not isinstance(origin, str):
        return None

    raw = origin.strip()
    if not raw or raw.lower() == "null":
        return None

    try:
        parsed = urlsplit(raw)
    except ValueError:
        return None

    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        return None
    if parsed.username or parsed.password:
        return None
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return None
    if parsed.path == "/" and raw.count("/") > 3:
        return None
    if not parsed.hostname:
        return None

    try:
        port = parsed.port
    except ValueError:
        return None

    hostname = parsed.hostname.lower().rstrip(".")
    if ":" in hostname:  # IPv6 literal
        host_display = f"[{hostname}]"
    else:
        host_display = hostname

    default_port = 80 if scheme == "http" else 443
    if port is not None and port != default_port:
        return f"{scheme}://{host_display}:{port}"
    return f"{scheme}://{host_display}"


def parse_allowed_origins(raw_origins: Any) -> List[str]:
    """Parse ``CORS_ALLOWED_ORIGINS`` (comma-separated string or iterable)."""
    if not raw_origins:
        return []

    if isinstance(raw_origins, str):
        candidates = raw_origins.split(",")
    elif isinstance(raw_origins, Iterable):
        candidates = [str(item) for item in raw_origins]
    else:
        return []

    allowed: List[str] = []
    for candidate in candidates:
        normalized = normalize_origin(candidate)
        if normalized and normalized not in allowed:
            allowed.append(normalized)
    return allowed


def _build_request_origin(scheme: Optional[str], host: Optional[str]) -> Optional[str]:
    """Build normalized same-origin string from request scheme and Host header."""
    if not scheme or not host:
        return None
    return normalize_origin(f"{scheme.strip().lower()}://{host.strip()}")


def is_origin_allowed(
    request_origin: Optional[str],
    *,
    allowed_origins: Any = "",
    request_scheme: Optional[str] = None,
    request_host: Optional[str] = None,
) -> Optional[str]:
    """Return normalized origin if permitted, otherwise ``None``.

    When ``CORS_ALLOWED_ORIGINS`` is empty (default), only same-origin requests
    matching ``{request_scheme}://{request_host}`` are permitted.
    """
    normalized_origin = normalize_origin(request_origin)
    if not normalized_origin:
        return None

    same_origin = _build_request_origin(request_scheme, request_host)
    if same_origin and normalized_origin == same_origin:
        return normalized_origin

    configured = parse_allowed_origins(allowed_origins)
    if normalized_origin in configured:
        return normalized_origin

    return None


def is_preflight_request(method: Optional[str], headers: Mapping[str, str]) -> bool:
    """Return True if request resembles a CORS OPTIONS preflight request."""
    if (method or "").upper() != "OPTIONS":
        return False
    return bool(
        headers.get("Origin")
        and (
            headers.get("Access-Control-Request-Method")
            or headers.get("access-control-request-method")
        )
    )


def build_cors_headers(
    *,
    path: Optional[str],
    method: Optional[str],
    origin: Optional[str],
    allowed_origins: Any = "",
    request_scheme: Optional[str] = None,
    request_host: Optional[str] = None,
    is_preflight: bool = False,
) -> Dict[str, str]:
    """Return CORS headers for allowed origins on API routes, or empty dict."""
    if not is_api_route(path):
        return {}

    matched_origin = is_origin_allowed(
        origin,
        allowed_origins=allowed_origins,
        request_scheme=request_scheme,
        request_host=request_host,
    )
    if not matched_origin:
        return {}

    headers: Dict[str, str] = {
        "Access-Control-Allow-Origin": matched_origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Expose-Headers": DEFAULT_CORS_EXPOSE_HEADERS,
        "Vary": "Origin",
    }

    if (method or "").upper() == "OPTIONS" or is_preflight:
        headers["Access-Control-Allow-Methods"] = DEFAULT_CORS_ALLOW_METHODS
        headers["Access-Control-Allow-Headers"] = DEFAULT_CORS_ALLOW_HEADERS
        headers["Access-Control-Max-Age"] = DEFAULT_CORS_MAX_AGE

    return headers


def strip_cors_headers(response: Any) -> Any:
    """Ensure no CORS headers remain on denied or non-API responses."""
    for name in _CORS_HEADER_NAMES:
        response.headers.pop(name, None)
    return response


def apply_cors_headers(
    response: Any,
    request: Any,
    *,
    allowed_origins: Any = "",
) -> Any:
    """Attach CORS headers to Flask/Werkzeug responses when allowed; strip otherwise."""
    strip_cors_headers(response)

    headers_map = getattr(request, "headers", {}) or {}
    origin = headers_map.get("Origin")
    method = getattr(request, "method", "GET")
    path = getattr(request, "path", "")
    scheme = getattr(request, "scheme", None)
    host = getattr(request, "host", None)

    cors_headers = build_cors_headers(
        path=path,
        method=method,
        origin=origin,
        allowed_origins=allowed_origins,
        request_scheme=scheme,
        request_host=host,
        is_preflight=is_preflight_request(method, headers_map),
    )
    if not cors_headers:
        return response

    for name, value in cors_headers.items():
        if name == "Vary":
            existing_vary = response.headers.get("Vary")
            if not existing_vary:
                response.headers["Vary"] = value
            else:
                parts = [p.strip() for p in existing_vary.split(",") if p.strip()]
                if not any(p.lower() == value.lower() for p in parts):
                    response.headers["Vary"] = ", ".join(parts + [value])
        else:
            response.headers[name] = value

    return response
