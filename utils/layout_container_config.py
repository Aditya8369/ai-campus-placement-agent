"""Consistent centered container layout rules across all application pages.

Defines shared max-width, horizontal centering, and responsive padding
tokens so every page uses one uniform centered layout.
"""

from __future__ import annotations

from typing import Dict


CENTERED_CONTAINER_CSS = """
.app-page-container {
  width: 100%;
  max-width: 1120px;
  margin-left: auto;
  margin-right: auto;
  padding-left: 1rem;
  padding-right: 1rem;
  box-sizing: border-box;
}
""".strip()


def get_page_container_config(page_name: str) -> Dict[str, object]:
    """Return consistent centered container classes and max-width for any page."""
    return {
        "page": page_name,
        "container_class": "app-page-container",
        "max_width_px": 1120,
        "centered": True,
    }
