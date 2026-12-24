#!/usr/bin/env python3
"""
Check translation key parity across `locales/*.json` against `locales/en.json` (#2548).

Usage:
    python scripts/check_locale_parity.py [--strict]
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCALES_DIR = ROOT / "locales"
BASE_LOCALE = LOCALES_DIR / "en.json"


def main() -> int:
    strict = "--strict" in sys.argv[1:]
    base = json.loads(BASE_LOCALE.read_text(encoding="utf-8"))
    base_keys = set(base.keys())
    total = len(base_keys)
    any_missing = False

    print(f"Base locale: en.json ({total} keys)")
    for path in sorted(LOCALES_DIR.glob("*.json")):
        if path.name == "en.json":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = sorted(base_keys - set(data.keys()))
        covered = total - len(missing)
        pct = (covered / total * 100.0) if total else 100.0
        print(f"  {path.name}: {covered}/{total} ({pct:.1f}%) — missing {len(missing)}")
        if missing:
            any_missing = True

    return 1 if strict and any_missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
