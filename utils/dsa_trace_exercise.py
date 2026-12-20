"""Step-by-step DSA execution trace helpers."""

from __future__ import annotations

from typing import Dict, List


def trace_binary_search(arr: List[int], target: int) -> List[Dict[str, int]]:
    """Return a step-by-step trace of binary search on a sorted list."""
    lo, hi = 0, len(arr) - 1
    steps: List[Dict[str, int]] = []
    while lo <= hi:
        mid = (lo + hi) // 2
        steps.append({"lo": lo, "mid": mid, "hi": hi, "value": arr[mid]})
        if arr[mid] == target:
            break
        if arr[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return steps
