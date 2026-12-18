"""Fallback labels and accessible-name checks when optional static assets fail.

Ensures navigation links, icon buttons, and form controls retain readable
text or accessible names and remain operable even if optional icon fonts,
SVGs, or decorative stylesheets fail to load.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional


SYSTEM_FONT_FALLBACK_STACK = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
)


@dataclass(frozen=True)
class ControlFallbackSpec:
    """Accessible fallback specification for a UI control."""

    control_id: str
    visible_label: str
    aria_label: str
    has_text_fallback: bool
    is_usable_without_assets: bool

    def to_dict(self) -> Dict[str, Any]:
        """Serialize control fallback specification."""
        return {
            "control_id": self.control_id,
            "visible_label": self.visible_label,
            "aria_label": self.aria_label,
            "has_text_fallback": self.has_text_fallback,
            "is_usable_without_assets": self.is_usable_without_assets,
        }


def build_control_fallback(
    control_id: str,
    visible_label: Optional[str] = None,
    aria_label: Optional[str] = None,
    icon_only: bool = False,
) -> ControlFallbackSpec:
    """Build a control spec guaranteeing a readable label when icons/fonts fail."""
    text = (visible_label or "").strip()
    aria = (aria_label or "").strip() or text
    has_fallback = bool(text) or bool(aria)
    if icon_only and not aria:
        raise ValueError(f"Icon-only control '{control_id}' must define an aria_label fallback.")

    return ControlFallbackSpec(
        control_id=control_id,
        visible_label=text or aria,
        aria_label=aria,
        has_text_fallback=has_fallback,
        is_usable_without_assets=has_fallback,
    )


def audit_controls_for_asset_resilience(
    controls: Iterable[Dict[str, Any]],
) -> List[str]:
    """Return IDs of controls that lack a readable text or aria-label fallback."""
    failing: List[str] = []
    for ctrl in controls or []:
        cid = str(ctrl.get("id") or "unknown")
        text = str(ctrl.get("text") or "").strip()
        aria = str(ctrl.get("aria_label") or "").strip()
        if not text and not aria:
            failing.append(cid)
    return failing
