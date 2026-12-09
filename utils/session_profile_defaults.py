"""Session-only student profile defaults service.

Stores optional student background defaults (branch, graduation_year,
target_roles, preferred_locations, goals, and skipped) strictly inside the
caller-supplied ``session_store`` mapping without writing to SQLite or disk.
"""

from collections.abc import Mapping, MutableMapping
from typing import Any, Dict, List, Optional

SESSION_DEFAULTS_KEY = "session_profile_defaults"

_DEFAULT_PROFILE: Dict[str, Any] = {
    "branch": "",
    "graduation_year": None,
    "target_roles": [],
    "preferred_locations": [],
    "goals": "",
    "skipped": False,
}


def _empty_defaults() -> Dict[str, Any]:
    return {
        "branch": _DEFAULT_PROFILE["branch"],
        "graduation_year": _DEFAULT_PROFILE["graduation_year"],
        "target_roles": [],
        "preferred_locations": [],
        "goals": _DEFAULT_PROFILE["goals"],
        "skipped": _DEFAULT_PROFILE["skipped"],
    }


def _normalize_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _normalize_graduation_year(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        year = int(text)
        return year if year > 0 else None
    return None


def _normalize_str_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw_items = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        raw_items = list(value)
    else:
        return []

    result: List[str] = []
    seen = set()
    for item in raw_items:
        cleaned = _normalize_str(item)
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _normalize_payload(data: Optional[Mapping[str, Any]], *, default_skipped: bool = False) -> Dict[str, Any]:
    if not isinstance(data, Mapping):
        defaults = _empty_defaults()
        defaults["skipped"] = default_skipped
        return defaults

    skipped = bool(data["skipped"]) if "skipped" in data else default_skipped
    return {
        "branch": _normalize_str(data.get("branch")),
        "graduation_year": _normalize_graduation_year(data.get("graduation_year")),
        "target_roles": _normalize_str_list(data.get("target_roles")),
        "preferred_locations": _normalize_str_list(data.get("preferred_locations")),
        "goals": _normalize_str(data.get("goals")),
        "skipped": skipped,
    }


def get_session_defaults(session_store: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Return a copy of the session-only student profile defaults."""
    if not isinstance(session_store, Mapping):
        return _empty_defaults()
    stored = session_store.get(SESSION_DEFAULTS_KEY)
    if not isinstance(stored, Mapping):
        return _empty_defaults()
    return _normalize_payload(stored, default_skipped=bool(stored.get("skipped", False)))


def save_session_defaults(
    session_store: MutableMapping[str, Any],
    data: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Validate and save student background defaults strictly in ``session_store``."""
    if not isinstance(session_store, MutableMapping):
        raise ValueError("session_store must be a mutable mapping.")

    normalized = _normalize_payload(data, default_skipped=False)
    session_store[SESSION_DEFAULTS_KEY] = normalized
    return get_session_defaults(session_store)


def skip_session_questionnaire(session_store: MutableMapping[str, Any]) -> Dict[str, Any]:
    """Mark the optional onboarding questionnaire as skipped in ``session_store``."""
    if not isinstance(session_store, MutableMapping):
        raise ValueError("session_store must be a mutable mapping.")

    current = get_session_defaults(session_store)
    current["skipped"] = True
    session_store[SESSION_DEFAULTS_KEY] = current
    return get_session_defaults(session_store)


def clear_session_defaults(session_store: Optional[MutableMapping[str, Any]]) -> Dict[str, Any]:
    """Clear any stored session profile defaults from ``session_store``."""
    if isinstance(session_store, MutableMapping):
        session_store.pop(SESSION_DEFAULTS_KEY, None)
    return _empty_defaults()


def is_questionnaire_pending(session_store: Optional[Mapping[str, Any]]) -> bool:
    """Return True when the user has neither saved defaults nor skipped the questionnaire."""
    if not isinstance(session_store, Mapping):
        return False

    defaults = get_session_defaults(session_store)
    if defaults["skipped"]:
        return False

    has_any_default = any(
        (
            bool(defaults["branch"]),
            defaults["graduation_year"] is not None,
            bool(defaults["target_roles"]),
            bool(defaults["preferred_locations"]),
            bool(defaults["goals"]),
        )
    )
    return not has_any_default
