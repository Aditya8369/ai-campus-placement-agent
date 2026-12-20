"""B+ tree node fanout and capacity calculator."""

from __future__ import annotations

from typing import Dict


def calculate_bplus_fanout(page_size_bytes: int, key_size_bytes: int, pointer_size_bytes: int, *, header_bytes: int = 0) -> Dict[str, int]:
    """Compute maximum order (max child pointers) for an internal B+ tree node."""
    usable = page_size_bytes - header_bytes
    if usable <= pointer_size_bytes or key_size_bytes <= 0 or pointer_size_bytes <= 0:
        raise ValueError("Invalid page, key, or pointer size.")
    max_keys = (usable - pointer_size_bytes) // (key_size_bytes + pointer_size_bytes)
    return {"max_keys": max_keys, "max_pointers": max_keys + 1}
