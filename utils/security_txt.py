"""RFC 9116 security.txt generator, expiry validator, and disclosure policy context (#1141).

Publishes `/.well-known/security.txt` from environment/Flask configuration so security
researchers can discover disclosure contacts, preferred languages, policy URL, and expiry.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple
from urllib.parse import urlsplit

import config


def _active_config(app_config: Optional[Mapping[str, Any]] = None) -> Mapping[str, Any]:
    if app_config is not None:
        return app_config
    try:
        from flask import current_app

        return current_app.config
    except Exception:
        return {}


def _get_cfg_str(key: str, default: str, app_config: Optional[Mapping[str, Any]] = None) -> str:
    cfg = _active_config(app_config)
    val = cfg.get(key)
    if val is None:
        val = getattr(config, key, default)
    return str(val if val is not None else default).strip()


def normalize_contact_uri(raw_contact: str) -> str:
    """Formats a security contact entry into an RFC 9116-compliant URI."""
    cleaned = raw_contact.strip()
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if lowered.startswith(("mailto:", "https://", "http://", "tel:")):
        return cleaned
    if "@" in cleaned and " " not in cleaned:
        return f"mailto:{cleaned}"
    return cleaned


def parse_contacts(raw_contacts: Optional[str]) -> List[str]:
    """Splits comma-separated contacts into RFC 9116 URI strings."""
    if not raw_contacts:
        return []
    contacts: List[str] = []
    for entry in raw_contacts.split(","):
        uri = normalize_contact_uri(entry)
        if uri and uri not in contacts:
            contacts.append(uri)
    return contacts


def parse_rfc9116_timestamp(raw_expires: str) -> datetime:
    """Parses an RFC 3339 / ISO-8601 timestamp string into a UTC-aware ``datetime``."""
    raw = (raw_expires or "").strip()
    if not raw:
        raise ValueError("SECURITY_TXT_EXPIRES is empty.")

    normalized = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError(
            f"SECURITY_TXT_EXPIRES '{raw}' must include a timezone offset or 'Z' (RFC 9116)."
        )
    return parsed.astimezone(timezone.utc)


def validate_security_txt_expiry(
    expires_str: Optional[str] = None,
    now: Optional[datetime] = None,
    app_config: Optional[Mapping[str, Any]] = None,
) -> Tuple[bool, str]:
    """Validates that the configured security.txt ``Expires`` timestamp is in the future."""
    raw = (
        expires_str
        if expires_str is not None
        else _get_cfg_str("SECURITY_TXT_EXPIRES", "2027-12-31T23:59:59Z", app_config)
    )
    try:
        expires_dt = parse_rfc9116_timestamp(raw)
    except ValueError as exc:
        return False, str(exc)

    current_utc = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if expires_dt <= current_utc:
        return (
            False,
            f"security.txt Expires timestamp '{raw}' is expired (<= {current_utc.isoformat()}).",
        )
    return True, f"security.txt Expires timestamp '{raw}' is valid until {expires_dt.isoformat()}."


def _resolve_base_url(base_url: Optional[str], app_config: Optional[Mapping[str, Any]]) -> str:
    candidate = (base_url or "").strip().rstrip("/")
    if not candidate:
        candidate = (
            _get_cfg_str("APP_BASE_URL", "", app_config)
            or _get_cfg_str("BASE_URL", "http://localhost:5000", app_config)
        ).rstrip("/")
    parsed = urlsplit(candidate)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return candidate
    return "http://localhost:5000"


def render_security_txt(
    app_config: Optional[Mapping[str, Any]] = None,
    base_url: Optional[str] = None,
) -> str:
    """Renders an RFC 9116-compliant ``security.txt`` document from configuration."""
    resolved_base = _resolve_base_url(base_url, app_config)

    contacts = parse_contacts(
        _get_cfg_str("SECURITY_TXT_CONTACT", "mailto:security@aicampus.edu", app_config)
    )
    if not contacts:
        contacts = ["mailto:security@aicampus.edu"]

    expires = _get_cfg_str("SECURITY_TXT_EXPIRES", "2027-12-31T23:59:59Z", app_config)
    languages = _get_cfg_str("SECURITY_TXT_LANGUAGES", "en", app_config) or "en"
    policy_url = (
        _get_cfg_str("SECURITY_TXT_POLICY_URL", "", app_config)
        or f"{resolved_base}/security"
    )
    canonical_url = (
        _get_cfg_str("SECURITY_TXT_CANONICAL_URL", "", app_config)
        or f"{resolved_base}/.well-known/security.txt"
    )
    acknowledgments_url = _get_cfg_str("SECURITY_TXT_ACKNOWLEDGMENTS_URL", "", app_config)
    encryption_url = _get_cfg_str("SECURITY_TXT_ENCRYPTION_KEY_URL", "", app_config)

    lines = [
        "# Vulnerability disclosure information (RFC 9116)",
        f"# Policy: {policy_url}",
        "",
    ]
    for contact in contacts:
        lines.append(f"Contact: {contact}")
    lines.append(f"Expires: {expires}")
    lines.append(f"Preferred-Languages: {languages}")
    lines.append(f"Policy: {policy_url}")
    lines.append(f"Canonical: {canonical_url}")
    if encryption_url:
        lines.append(f"Encryption: {encryption_url}")
    if acknowledgments_url:
        lines.append(f"Acknowledgments: {acknowledgments_url}")

    return "\n".join(lines) + "\n"


def get_disclosure_policy_context(
    app_config: Optional[Mapping[str, Any]] = None,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Returns structured template context for the vulnerability disclosure policy page."""
    resolved_base = _resolve_base_url(base_url, app_config)
    contacts = parse_contacts(
        _get_cfg_str("SECURITY_TXT_CONTACT", "mailto:security@aicampus.edu", app_config)
    ) or ["mailto:security@aicampus.edu"]
    primary_email = next(
        (c[len("mailto:") :] for c in contacts if c.lower().startswith("mailto:")),
        "security@aicampus.edu",
    )
    expires = _get_cfg_str("SECURITY_TXT_EXPIRES", "2027-12-31T23:59:59Z", app_config)
    languages = _get_cfg_str("SECURITY_TXT_LANGUAGES", "en", app_config) or "en"
    is_valid, expiry_message = validate_security_txt_expiry(expires_str=expires, app_config=app_config)

    return {
        "contacts": contacts,
        "primary_email": primary_email,
        "expires": expires,
        "expiry_valid": is_valid,
        "expiry_message": expiry_message,
        "preferred_languages": languages,
        "security_txt_url": f"{resolved_base}/.well-known/security.txt",
        "policy_url": _get_cfg_str("SECURITY_TXT_POLICY_URL", "", app_config)
        or f"{resolved_base}/security",
        "advisories_url": "https://github.com/deepikagandla74/ai-campus-placement-agent/security/advisories/new",
    }


def check_security_txt(
    app_config: Optional[Mapping[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Tuple[bool, str]:
    """Verifies RFC 9116 required fields and confirms ``Expires`` is not in the past."""
    rendered = render_security_txt(app_config=app_config)
    required_prefixes = ("Contact:", "Expires:", "Preferred-Languages:", "Policy:", "Canonical:")
    missing = [
        prefix
        for prefix in required_prefixes
        if not any(line.startswith(prefix) for line in rendered.splitlines())
    ]
    if missing:
        return False, f"security.txt missing required RFC 9116 fields: {', '.join(missing)}"

    return validate_security_txt_expiry(now=now, app_config=app_config)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint supporting ``--check`` to fail CI when security.txt is expired."""
    parser = argparse.ArgumentParser(description="Validate RFC 9116 security.txt configuration.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate required RFC 9116 fields and ensure Expires is in the future.",
    )
    args = parser.parse_args(argv)
    if args.check:
        ok, msg = check_security_txt()
        print(msg)
        return 0 if ok else 1

    print(render_security_txt(), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
