"""Responsive modal dialog layout and focus-trap helpers for browser zoom.

Ensures modal dialogs remain scrollable within the viewport at high zoom
levels (e.g., 200%-400%), keep close/submit controls reachable, and trap
keyboard focus inside the dialog until closed.
"""

from __future__ import annotations

from typing import Dict


MODAL_ZOOM_SAFE_CSS = """
.modal-dialog {
  max-height: calc(100dvh - 2rem);
  max-width: calc(100vw - 2rem);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.modal-dialog__body {
  overflow-y: auto;
  flex: 1 1 auto;
}
.modal-dialog__header,
.modal-dialog__footer {
  flex-shrink: 0;
}
""".strip()


def build_modal_accessibility_config(
    dialog_id: str,
    title_id: str,
) -> Dict[str, object]:
    """Return ARIA and focus-trap attributes for a zoom-safe modal dialog."""
    return {
        "id": dialog_id,
        "role": "dialog",
        "aria_modal": "true",
        "aria_labelledby": title_id,
        "trap_focus": True,
        "restore_focus_on_close": True,
    }
