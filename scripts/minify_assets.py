#!/usr/bin/env python3
"""
Lightweight Asset Minification Pipeline (#2283)
===============================================
Generates minified production copies of `static/css/*.css` and `static/js/*.js`
into `static/dist/` with short SHA-256 content hashes and writes a manifest at
`static/dist/manifest.json` while keeping readable source files untouched.

Usage:
    python scripts/minify_assets.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "static"
DIST_DIR = STATIC_DIR / "dist"


def minify_css(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*([{}:;,>+~])\s*", r"\1", text)
    text = text.replace(";}", "}")
    return text.strip()


def minify_js(text: str) -> str:
    # Remove block comments and safe full-line // comments without touching URLs
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        lines.append(stripped)
    return "\n".join(lines)


def build() -> dict[str, str]:
    manifest: dict[str, str] = {}
    for subdir, pattern, minifier, ext in (
        ("css", "*.css", minify_css, ".min.css"),
        ("js", "*.js", minify_js, ".min.js"),
    ):
        src_dir = STATIC_DIR / subdir
        out_dir = DIST_DIR / subdir
        if not src_dir.exists():
            continue
        out_dir.mkdir(parents=True, exist_ok=True)
        for src in sorted(src_dir.glob(pattern)):
            if src.name.endswith(".min.css") or src.name.endswith(".min.js"):
                continue
            raw = src.read_text(encoding="utf-8", errors="ignore")
            minified = minifier(raw).encode("utf-8")
            digest = hashlib.sha256(minified).hexdigest()[:8]
            out_name = f"{src.stem}.{digest}{ext}"
            (out_dir / out_name).write_bytes(minified)
            manifest[f"{subdir}/{src.name}"] = f"dist/{subdir}/{out_name}"

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    result = build()
    print(f"Minified {len(result)} assets into {DIST_DIR.relative_to(ROOT)}")
