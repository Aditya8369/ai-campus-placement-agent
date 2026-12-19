"""
Application Semantic Versioning Helper (#2228)
==============================================
Resolves the running application version from ``APP_VERSION`` (optional env
override) or ``pyproject.toml`` and validates strict ``vX.Y.Z`` SemVer tags.
"""

from __future__ import annotations

import os
import re
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent

SEMVER_BODY_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
SEMVER_TAG_RE = re.compile(
    r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)


def is_valid_version_tag(tag: str) -> bool:
    """Return True only if ``tag`` matches strict Semantic Versioning ``vX.Y.Z``."""
    return bool(SEMVER_TAG_RE.match(str(tag or "").strip()))


def is_prerelease_tag(tag: str) -> bool:
    """Return True when a valid SemVer tag contains a pre-release identifier."""
    match = SEMVER_TAG_RE.match(str(tag or "").strip())
    return bool(match and match.group(4))


def normalize_version(raw: str) -> str:
    """Normalize an application version string (strip optional leading 'v' or package@ prefix)."""
    text = str(raw or "").strip()
    if "@" in text:
        text = text.rsplit("@", 1)[-1].strip()
    if text.startswith("v") and len(text) > 1 and text[1].isdigit():
        text = text[1:]
    return text


@lru_cache(maxsize=4)
def _read_pyproject_version(pyproject_path: str) -> str:
    path = Path(pyproject_path)
    if not path.is_file():
        return "1.0.0"
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
        version = str((parsed.get("project") or {}).get("version") or "").strip()
        return normalize_version(version) or "1.0.0"
    except Exception:
        return "1.0.0"


def get_app_version(pyproject_path: Optional[Path] = None) -> str:
    """Return running SemVer string from ``APP_VERSION`` env override or ``pyproject.toml``."""
    env_override = normalize_version(os.getenv("APP_VERSION", ""))
    if env_override:
        return env_override
    target = pyproject_path or (REPO_ROOT / "pyproject.toml")
    return _read_pyproject_version(str(target))


def get_version_info(pyproject_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return structured version metadata for health endpoints and templates."""
    version = get_app_version(pyproject_path=pyproject_path)
    tag = f"v{version}" if SEMVER_BODY_RE.match(version) else version
    return {
        "version": version,
        "tag": tag,
        "is_semver": bool(SEMVER_BODY_RE.match(version)),
    }
