"""Locale translation key-parity checker."""

from __future__ import annotations

from typing import Dict, List, Mapping


def check_locale_key_parity(
    base_locale: Mapping[str, str],
    target_locales: Mapping[str, Mapping[str, str]],
) -> Dict[str, List[str]]:
    """Return missing translation keys for each target locale compared to base_locale."""
    base_keys = set((base_locale or {}).keys())
    missing_by_locale: Dict[str, List[str]] = {}
    for locale_code, translations in (target_locales or {}).items():
        target_keys = set((translations or {}).keys())
        missing = sorted(base_keys - target_keys)
        if missing:
            missing_by_locale[str(locale_code)] = missing
    return missing_by_locale
