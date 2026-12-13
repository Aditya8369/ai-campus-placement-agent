"""Runtime helper exposing WebP and responsive srcset metadata for Jinja templates (#1140)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "static"
DEFAULT_MANIFEST_PATH = DEFAULT_STATIC_DIR / "image_manifest.json"


def load_image_manifest(manifest_path: Path = DEFAULT_MANIFEST_PATH) -> Dict[str, Any]:
    """Loads generated responsive image manifest if present on disk."""
    if not manifest_path.is_file():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        images = data.get("images", {})
        return images if isinstance(images, dict) else {}
    except (OSError, ValueError):
        return {}


def get_responsive_image_info(
    src_path: Optional[str],
    default_width: int = 28,
    default_height: int = 28,
    sizes: str = "",
    static_dir: Path = DEFAULT_STATIC_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> Dict[str, Any]:
    """Returns WebP/srcset sources and explicit width/height attributes for a static image.

    Remote ``https://`` URLs and SVGs pass through untouched with explicit fallback dimensions.
    """
    raw = str(src_path or "").strip()
    result: Dict[str, Any] = {
        "src": raw,
        "is_picture": False,
        "webp_srcset": "",
        "fallback_srcset": "",
        "sizes": sizes,
        "width": default_width,
        "height": default_height,
    }
    if not raw or not raw.startswith("/static/"):
        return result

    ext = Path(raw).suffix.lower()
    if ext == ".svg":
        return result

    manifest = load_image_manifest(manifest_path)
    entry = manifest.get(raw)
    if isinstance(entry, dict):
        webp_entries = entry.get("webp_srcset") or []
        fb_entries = entry.get("fallback_srcset") or []
        webp_srcset = ", ".join(f"{e['url']} {e['width']}w" for e in webp_entries if e.get("url"))
        fb_srcset = ", ".join(f"{e['url']} {e['width']}w" for e in fb_entries if e.get("url"))
        if not webp_srcset and entry.get("webp"):
            webp_srcset = str(entry["webp"])

        if webp_srcset:
            result["is_picture"] = True
            result["webp_srcset"] = webp_srcset
            result["fallback_srcset"] = fb_srcset
        if entry.get("width") and entry.get("height"):
            result["width"] = int(entry["width"])
            result["height"] = int(entry["height"])
        return result

    # Fallback probe on disk if image was added without rebuilding manifest yet
    rel = raw[len("/static/") :]
    candidate = static_dir / rel
    webp_sibling = candidate.with_suffix(".webp")
    if webp_sibling.is_file():
        result["is_picture"] = True
        result["webp_srcset"] = f"/static/{webp_sibling.relative_to(static_dir).as_posix()}"

    return result
