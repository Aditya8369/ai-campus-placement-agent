"""Trusted reverse-proxy, Host-header validation, and external URL helpers (#1142).

Protects against Host-header poisoning in password reset / email links and ensures
forwarded client IP and scheme headers (`X-Forwarded-For`, `X-Forwarded-Proto`)
are honored only according to explicitly configured trusted proxy hops.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple
from urllib.parse import urlsplit

import config

_INVALID_HOST_CHARS_RE = re.compile(r"[\s@/\\?#,\x00-\x1f\x7f]")


def parse_allowed_hosts(raw_hosts: Any) -> List[str]:
    """Parses ALLOWED_HOSTS from a comma-separated string or iterable of host patterns."""
    if not raw_hosts:
        return []
    if isinstance(raw_hosts, str):
        items = raw_hosts.split(",")
    elif isinstance(raw_hosts, Iterable):
        items = [str(item) for item in raw_hosts]
    else:
        return []

    parsed: List[str] = []
    for item in items:
        cleaned = item.strip().lower().rstrip(".")
        if cleaned and cleaned not in parsed:
            parsed.append(cleaned)
    return parsed


def extract_host_and_port(host_header: Optional[str]) -> Optional[Tuple[str, Optional[str]]]:
    """Parses and validates an HTTP Host header into ``(hostname, port)``.

    Returns ``None`` if the header is missing or syntactically invalid.
    """
    if not host_header or not isinstance(host_header, str):
        return None
    raw = host_header.strip()
    if not raw or _INVALID_HOST_CHARS_RE.search(raw):
        return None

    # Bracketed IPv6 host literal, e.g. "[::1]" or "[::1]:5000"
    if raw.startswith("["):
        end_idx = raw.find("]")
        if end_idx == -1:
            return None
        ipv6_host = raw[1:end_idx].lower()
        if not ipv6_host:
            return None
        remainder = raw[end_idx + 1 :]
        if not remainder:
            return ipv6_host, None
        if not remainder.startswith(":"):
            return None
        port = remainder[1:]
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            return None
        return ipv6_host, port

    if ":" in raw:
        host_part, port = raw.rsplit(":", 1)
        if ":" in host_part or not host_part:
            return None
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            return None
        return host_part.lower().rstrip("."), port

    return raw.lower().rstrip("."), None


def _pattern_matches_host(pattern: str, hostname: str, port: Optional[str]) -> bool:
    if pattern == "*":
        return True

    parsed_pat = extract_host_and_port(pattern)
    if parsed_pat is None:
        # Handle leading-dot wildcard domain patterns like ".example.edu" or ".example.edu:8443"
        if pattern.startswith("."):
            pat_host = pattern
            pat_port: Optional[str] = None
            if ":" in pattern:
                maybe_host, maybe_port = pattern.rsplit(":", 1)
                if maybe_port.isdigit():
                    pat_host, pat_port = maybe_host, maybe_port
            if pat_port is not None and port != pat_port:
                return False
            base = pat_host.lstrip(".")
            return bool(base) and (hostname == base or hostname.endswith("." + base))
        return False

    pat_host, pat_port = parsed_pat
    if pat_port is not None and port != pat_port:
        return False

    if pat_host.startswith("."):
        base = pat_host.lstrip(".")
        return bool(base) and (hostname == base or hostname.endswith("." + base))

    return hostname == pat_host


def is_host_allowed(host_header: Optional[str], allowed_hosts: Iterable[str]) -> bool:
    """Returns ``True`` only when ``host_header`` is valid and matches ``allowed_hosts``."""
    parsed = extract_host_and_port(host_header)
    if parsed is None:
        return False
    hostname, port = parsed
    patterns = parse_allowed_hosts(allowed_hosts)
    if not patterns:
        return False
    return any(_pattern_matches_host(pattern, hostname, port) for pattern in patterns)


def _active_app_config(app_config: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
    if app_config is not None:
        return app_config
    try:
        from flask import current_app

        return current_app.config
    except Exception:
        return {}


def should_enforce_host_validation(app_config: Optional[Mapping[str, Any]] = None) -> bool:
    """Determines whether incoming Host headers must be strictly validated."""
    cfg = _active_app_config(app_config)
    explicit = cfg.get("ENFORCE_HOST_VALIDATION")
    if explicit is not None:
        return bool(explicit)
    if cfg.get("TESTING"):
        return False
    app_env = str(cfg.get("APP_ENV", getattr(config, "APP_ENV", "production"))).strip().lower()
    return app_env == "production"


def get_effective_allowed_hosts(app_config: Optional[Mapping[str, Any]] = None) -> List[str]:
    """Returns configured ALLOWED_HOSTS patterns from app config or config.py."""
    cfg = _active_app_config(app_config)
    raw = cfg.get("ALLOWED_HOSTS")
    if raw is None:
        raw = getattr(config, "ALLOWED_HOSTS", "")
    return parse_allowed_hosts(raw)


def validate_request_host(req: Any = None, app_config: Optional[Mapping[str, Any]] = None) -> Tuple[bool, str]:
    """Validates an incoming Flask request's Host header against ALLOWED_HOSTS.

    Returns ``(True, "")`` if valid or enforcement is disabled, else ``(False, reason)``.
    """
    cfg = _active_app_config(app_config)
    if not should_enforce_host_validation(cfg):
        return True, ""

    if req is None:
        from flask import request as flask_request

        req = flask_request

    host_header = req.headers.get("Host", "") if req is not None else ""
    allowed_hosts = get_effective_allowed_hosts(cfg)
    if not allowed_hosts:
        return False, "Host validation rejected request: ALLOWED_HOSTS is not configured in production."
    if not is_host_allowed(host_header, allowed_hosts):
        return False, f"Invalid or disallowed Host header: '{host_header}'."
    return True, ""


def _read_non_negative_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return max(0, int(default))
    try:
        return max(0, int(value))
    except (ValueError, TypeError):
        return max(0, int(default))


def configure_proxy_fix(app: Any) -> Dict[str, int]:
    """Applies Werkzeug ProxyFix only for explicitly configured trusted proxy hop counts."""
    from werkzeug.middleware.proxy_fix import ProxyFix

    base_count = _read_non_negative_int(
        app.config.get("TRUSTED_PROXY_COUNT", getattr(config, "TRUSTED_PROXY_COUNT", 0)),
        0,
    )
    x_for = _read_non_negative_int(
        app.config.get("TRUSTED_PROXY_FOR", getattr(config, "TRUSTED_PROXY_FOR", base_count)),
        base_count,
    )
    x_proto = _read_non_negative_int(
        app.config.get("TRUSTED_PROXY_PROTO", getattr(config, "TRUSTED_PROXY_PROTO", base_count)),
        base_count,
    )
    x_host = _read_non_negative_int(
        app.config.get("TRUSTED_PROXY_HOST", getattr(config, "TRUSTED_PROXY_HOST", 0)),
        0,
    )
    x_prefix = _read_non_negative_int(
        app.config.get("TRUSTED_PROXY_PREFIX", getattr(config, "TRUSTED_PROXY_PREFIX", 0)),
        0,
    )

    app.config["TRUSTED_PROXY_COUNT"] = base_count
    app.config["TRUSTED_PROXY_FOR"] = x_for
    app.config["TRUSTED_PROXY_PROTO"] = x_proto
    app.config["TRUSTED_PROXY_HOST"] = x_host
    app.config["TRUSTED_PROXY_PREFIX"] = x_prefix

    if any(val > 0 for val in (x_for, x_proto, x_host, x_prefix)):
        # Avoid stacking ProxyFix twice if create_app or test harness reconfigures wsgi_app.
        wsgi_app = getattr(app, "_unwrapped_wsgi_app", app.wsgi_app)
        app._unwrapped_wsgi_app = wsgi_app
        app.wsgi_app = ProxyFix(
            wsgi_app,
            x_for=x_for,
            x_proto=x_proto,
            x_host=x_host,
            x_prefix=x_prefix,
        )
    elif hasattr(app, "_unwrapped_wsgi_app"):
        app.wsgi_app = app._unwrapped_wsgi_app

    return {
        "x_for": x_for,
        "x_proto": x_proto,
        "x_host": x_host,
        "x_prefix": x_prefix,
    }


def get_client_ip(req: Any = None, app_config: Optional[Mapping[str, Any]] = None) -> str:
    """Returns the client IP address using only trusted proxy hops.

    When ``TRUSTED_PROXY_FOR`` is 0 (default), forwarded headers (``X-Forwarded-For``,
    ``X-Real-IP``) are ignored and ``request.remote_addr`` is returned directly.
    When ``TRUSTED_PROXY_FOR`` > 0, uses the WSGI ``ProxyFix``-resolved ``remote_addr``
    when available, or reads ``N`` hops from the right of ``X-Forwarded-For`` if
    called inside a direct request context bypassing WSGI middleware.
    """
    if req is None:
        try:
            from flask import request as flask_request

            req = flask_request
        except Exception:
            return "127.0.0.1"

    if req is None:
        return "127.0.0.1"

    cfg = _active_app_config(app_config)
    base_count = _read_non_negative_int(
        cfg.get("TRUSTED_PROXY_COUNT", getattr(config, "TRUSTED_PROXY_COUNT", 0)),
        0,
    )
    trusted_for = _read_non_negative_int(
        cfg.get("TRUSTED_PROXY_FOR", getattr(config, "TRUSTED_PROXY_FOR", base_count)),
        base_count,
    )

    if trusted_for <= 0:
        return getattr(req, "remote_addr", None) or "127.0.0.1"

    environ = getattr(req, "environ", {}) or {}
    if "werkzeug.proxy_fix.orig" in environ:
        return getattr(req, "remote_addr", None) or "127.0.0.1"

    headers = getattr(req, "headers", {}) or {}
    raw_xff = headers.get("X-Forwarded-For", "")
    if raw_xff:
        hops = [part.strip() for part in raw_xff.split(",") if part.strip()]
        if len(hops) >= trusted_for:
            return hops[-trusted_for]

    if trusted_for == 1:
        x_real_ip = headers.get("X-Real-IP", "").strip()
        if x_real_ip:
            return x_real_ip

    return getattr(req, "remote_addr", None) or "127.0.0.1"


def get_configured_base_url(app_config: Optional[Mapping[str, Any]] = None) -> str:
    """Returns the canonical external base URL from configuration, never request headers."""
    cfg = _active_app_config(app_config)
    raw = (
        cfg.get("APP_BASE_URL")
        or cfg.get("BASE_URL")
        or getattr(config, "APP_BASE_URL", None)
        or getattr(config, "BASE_URL", None)
        or "http://localhost:5000"
    )
    cleaned = str(raw).strip().rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return cleaned
    return "http://localhost:5000"


def build_external_url(path: str, app_config: Optional[Mapping[str, Any]] = None) -> str:
    """Constructs an absolute application URL anchored to ``APP_BASE_URL`` / ``BASE_URL``."""
    base = get_configured_base_url(app_config)
    rel = "/" + str(path or "").lstrip("/")
    return f"{base}{rel}"
