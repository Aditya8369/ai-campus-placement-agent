"""Focused HTML template accessibility check helpers."""

from __future__ import annotations

import re
from typing import List

_IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_ALT_ATTR_RE = re.compile(r"\balt\s*=", re.IGNORECASE)


def find_images_missing_alt(html: str) -> List[str]:
    """Return <img> tags that are missing an alt attribute."""
    return [tag for tag in _IMG_TAG_RE.findall(html or "") if not _ALT_ATTR_RE.search(tag)]
