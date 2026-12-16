"""Pre-render theme initialization helpers to prevent flash of wrong theme.

Resolves the saved or system-preferred theme on the server/head-script level
so the correct theme class/attribute is applied before first paint, with a safe
fallback if stored preference data is unavailable.
"""

from __future__ import annotations

from typing import Optional


SUPPORTED_THEMES = ("light", "dark", "system")


def resolve_initial_theme(
    saved_theme: Optional[str],
    system_prefers_dark: bool = False,
) -> str:
    """Resolve the effective initial theme ('light' or 'dark') before render."""
    cleaned = (saved_theme or "").strip().lower()
    if cleaned in ("light", "dark"):
        return cleaned
    return "dark" if system_prefers_dark else "light"


def build_inline_theme_init_script(storage_key: str = "placement_theme") -> str:
    """Return a non-blocking inline <script> snippet for <head> to prevent FOUC."""
    safe_key = storage_key.replace("'", "")
    return (
        "(function(){try{"
        f"var t=localStorage.getItem('{safe_key}');"
        "var d=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches;"
        "var r=(t==='light'||t==='dark')?t:(d?'dark':'light');"
        "document.documentElement.setAttribute('data-theme',r);"
        "}catch(e){document.documentElement.setAttribute('data-theme','light');}})();"
    )
