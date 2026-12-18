"""Responsive toast notification placement and live-region configuration.

Ensures toast messages reposition cleanly on narrow/mobile viewports so they
do not obscure form inputs or action buttons, and expose appropriate ARIA
live-region attributes for assistive technology.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


MOBILE_BREAKPOINT_PX = 640


@dataclass(frozen=True)
class ToastDisplayConfig:
    """Responsive placement and accessibility configuration for a toast."""

    position: str  # "top-center" on mobile, "bottom-right" on desktop
    aria_live: str
    role: str
    auto_dismiss_ms: int
    dismissible: bool
    avoids_controls: bool

    def to_dict(self) -> Dict[str, Any]:
        """Serialize toast configuration for frontend rendering."""
        return {
            "position": self.position,
            "aria_live": self.aria_live,
            "role": self.role,
            "auto_dismiss_ms": self.auto_dismiss_ms,
            "dismissible": self.dismissible,
            "avoids_controls": self.avoids_controls,
        }


def compute_toast_display_config(
    viewport_width_px: int,
    severity: str = "info",
    has_validation_errors: bool = False,
) -> ToastDisplayConfig:
    """Compute non-obscuring toast placement and ARIA settings for the viewport."""
    is_mobile = int(viewport_width_px) <= MOBILE_BREAKPOINT_PX
    sev = (severity or "info").strip().lower()
    is_urgent = sev in ("error", "warning") or has_validation_errors

    position = "top-center" if is_mobile else "bottom-right"
    aria_live = "assertive" if is_urgent else "polite"
    role = "alert" if is_urgent else "status"
    auto_dismiss_ms = 0 if is_urgent else 4500

    return ToastDisplayConfig(
        position=position,
        aria_live=aria_live,
        role=role,
        auto_dismiss_ms=auto_dismiss_ms,
        dismissible=True,
        avoids_controls=True,
    )
