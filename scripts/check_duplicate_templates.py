#!/usr/bin/env python3
"""
Check for duplicate or near-duplicate template filenames in `templates/` (#2593).

Detects:
  1. Exact normalized-name collisions (ignoring underscores, hyphens, and case).
  2. High-similarity filename pairs (possible typos such as `concurrenylab.html`
     vs `concurrency_lab.html`).

Usage:
    python scripts/check_duplicate_templates.py [--strict]
"""

from __future__ import annotations

import difflib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATES_DIR = ROOT / "templates"


def normalize(name: str) -> str:
    stem = name.lower().removesuffix(".html")
    return re.sub(r"[_\-\s]+", "", stem)


def find_duplicates(templates_dir: pathlib.Path = TEMPLATES_DIR, threshold: float = 0.88):
    files = sorted(p.name for p in templates_dir.glob("*.html") if p.is_file())
    exact: dict[str, list[str]] = {}
    for fname in files:
        exact.setdefault(normalize(fname), []).append(fname)
    exact_groups = [group for group in exact.values() if len(group) > 1]

    similar_pairs: list[tuple[str, str, float]] = []
    for i, a in enumerate(files):
        na = normalize(a)
        for b in files[i + 1 :]:
            nb = normalize(b)
            if na == nb:
                continue
            ratio = difflib.SequenceMatcher(None, na, nb).ratio()
            if ratio >= threshold:
                similar_pairs.append((a, b, round(ratio, 3)))
    return exact_groups, similar_pairs


def main() -> int:
    strict = "--strict" in sys.argv[1:]
    exact_groups, similar_pairs = find_duplicates()

    if exact_groups:
        print("Normalized duplicate template groups:")
        for group in exact_groups:
            print("  -", ", ".join(group))
    if similar_pairs:
        print("Near-duplicate (possible typo) template pairs:")
        for a, b, ratio in similar_pairs:
            print(f"  - {a} <-> {b} (similarity={ratio})")

    if not exact_groups and not similar_pairs:
        print("OK: No duplicate or near-duplicate template filenames detected.")
        return 0
    return 1 if strict and exact_groups else 0


if __name__ == "__main__":
    raise SystemExit(main())
