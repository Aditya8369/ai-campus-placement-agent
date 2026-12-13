#!/usr/bin/env python3
"""Static image optimizer (WebP + responsive srcset variants) and CI size-budget checker (#1140).

Usage:
    python scripts/optimize_images.py
    python scripts/optimize_images.py --check --max-bytes 102400
    python scripts/optimize_images.py --check --max-bytes 102400 --strict-size --verify-webp
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "static"
DEFAULT_MANIFEST_PATH = DEFAULT_STATIC_DIR / "image_manifest.json"
DEFAULT_MAX_IMAGE_BYTES = 100 * 1024  # 100 KB per static image
DEFAULT_RESPONSIVE_WIDTHS: Tuple[int, ...] = (64, 128, 192, 384, 512)

RASTER_SOURCE_EXTS = {".png", ".jpg", ".jpeg"}
ALL_AUDIT_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico"}
_VARIANT_SUFFIX_RE = re.compile(r"-\d+w$", re.IGNORECASE)


def is_generated_variant(path: Path) -> bool:
    """Returns True if ``path`` is a generated ``-<w>w`` responsive variant or WebP derivative."""
    if path.suffix.lower() == ".webp":
        # Treat .webp as generated if a .png/.jpg/.jpeg source exists alongside it or if it has -<w>w suffix
        if _VARIANT_SUFFIX_RE.search(path.stem):
            return True
        for src_ext in RASTER_SOURCE_EXTS:
            if path.with_suffix(src_ext).is_file():
                return True
    return bool(_VARIANT_SUFFIX_RE.search(path.stem))


def find_source_raster_images(static_dir: Path = DEFAULT_STATIC_DIR) -> List[Path]:
    """Discovers non-variant source PNG/JPEG images inside ``static_dir``."""
    if not static_dir.is_dir():
        return []
    sources: List[Path] = []
    for path in sorted(static_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in RASTER_SOURCE_EXTS:
            continue
        if is_generated_variant(path):
            continue
        sources.append(path)
    return sources


def _variant_path(src_path: Path, width: int, ext: str) -> Path:
    return src_path.with_name(f"{src_path.stem}-{width}w{ext}")


def _to_static_url(path: Path, static_dir: Path) -> str:
    rel = path.relative_to(static_dir).as_posix()
    return f"/static/{rel}"


def optimize_single_image(
    src_path: Path,
    static_dir: Path = DEFAULT_STATIC_DIR,
    widths: Sequence[int] = DEFAULT_RESPONSIVE_WIDTHS,
    quality: int = 82,
) -> Dict[str, Any]:
    """Generates a WebP version and downscaled responsive sizes for one raster image."""
    from PIL import Image

    with Image.open(src_path) as img:
        orig_w, orig_h = img.size
        has_alpha = img.mode in ("RGBA", "LA", "P")
        working = img.convert("RGBA") if has_alpha else img.convert("RGB")

        # 1. Full-resolution WebP sibling
        webp_full = src_path.with_suffix(".webp")
        working.save(webp_full, format="WEBP", quality=quality, method=6)

        srcset_webp: List[Dict[str, Any]] = []
        srcset_fallback: List[Dict[str, Any]] = []
        orig_ext = src_path.suffix.lower()

        target_widths = sorted({w for w in widths if 0 < w < orig_w})
        for w in target_widths:
            h = max(1, int(round((orig_h * w) / orig_w)))
            resized = working.resize((w, h), Image.Resampling.LANCZOS)

            webp_var = _variant_path(src_path, w, ".webp")
            resized.save(webp_var, format="WEBP", quality=quality, method=6)
            srcset_webp.append(
                {
                    "url": _to_static_url(webp_var, static_dir),
                    "width": w,
                    "height": h,
                    "bytes": webp_var.stat().st_size,
                }
            )

            fb_var = _variant_path(src_path, w, orig_ext)
            if orig_ext in (".jpg", ".jpeg"):
                resized.convert("RGB").save(fb_var, format="JPEG", quality=quality, optimize=True)
            elif has_alpha and img.mode == "P":
                resized.quantize(colors=256).save(fb_var, format="PNG", optimize=True)
            else:
                resized.save(fb_var, format="PNG", optimize=True)

            # Avoid keeping a resized fallback file that is larger than the original asset
            if fb_var.stat().st_size >= src_path.stat().st_size:
                fb_var.unlink()
            else:
                srcset_fallback.append(
                    {
                        "url": _to_static_url(fb_var, static_dir),
                        "width": w,
                        "height": h,
                        "bytes": fb_var.stat().st_size,
                    }
                )

        # Include full resolution as the largest srcset descriptor
        srcset_webp.append(
            {
                "url": _to_static_url(webp_full, static_dir),
                "width": orig_w,
                "height": orig_h,
                "bytes": webp_full.stat().st_size,
            }
        )
        srcset_fallback.append(
            {
                "url": _to_static_url(src_path, static_dir),
                "width": orig_w,
                "height": orig_h,
                "bytes": src_path.stat().st_size,
            }
        )

    return {
        "source": _to_static_url(src_path, static_dir),
        "webp": _to_static_url(webp_full, static_dir),
        "width": orig_w,
        "height": orig_h,
        "original_bytes": src_path.stat().st_size,
        "webp_bytes": webp_full.stat().st_size,
        "webp_srcset": srcset_webp,
        "fallback_srcset": srcset_fallback,
    }


def optimize_all_images(
    static_dir: Path = DEFAULT_STATIC_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    widths: Sequence[int] = DEFAULT_RESPONSIVE_WIDTHS,
    quality: int = 82,
) -> Dict[str, Any]:
    """Optimizes all static PNG/JPEG images and writes ``static/image_manifest.json``."""
    entries: Dict[str, Any] = {}
    for src in find_source_raster_images(static_dir):
        entry = optimize_single_image(src, static_dir=static_dir, widths=widths, quality=quality)
        entries[entry["source"]] = entry

    payload = {
        "version": "1.0",
        "widths": list(widths),
        "images": dict(sorted(entries.items())),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def audit_static_images(
    static_dir: Path = DEFAULT_STATIC_DIR,
    max_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
    verify_webp: bool = False,
) -> Dict[str, Any]:
    """Audits static image sizes against ``max_bytes`` and checks WebP companion presence."""
    all_images: List[Dict[str, Any]] = []
    oversized: List[Dict[str, Any]] = []
    missing_webp: List[str] = []

    if static_dir.is_dir():
        for path in sorted(static_dir.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in ALL_AUDIT_IMAGE_EXTS:
                continue
            size = path.stat().st_size
            rel_url = _to_static_url(path, static_dir)
            info = {"path": rel_url, "bytes": size}
            all_images.append(info)
            if size > max_bytes:
                oversized.append(info)
            if (
                verify_webp
                and path.suffix.lower() in RASTER_SOURCE_EXTS
                and not is_generated_variant(path)
                and not path.with_suffix(".webp").is_file()
            ):
                missing_webp.append(rel_url)

    return {
        "total_images": len(all_images),
        "total_bytes": sum(i["bytes"] for i in all_images),
        "max_bytes": max_bytes,
        "oversized": oversized,
        "missing_webp": missing_webp,
    }


def format_audit_summary(audit: Dict[str, Any]) -> str:
    """Formats a concise Markdown report of image size budgets and warnings."""
    lines = [
        "## Static Image Optimization & Size Budget Audit",
        "",
        f"- **Scanned Images**: `{audit['total_images']}` "
        f"(`{audit['total_bytes'] / 1024:.1f} KB` total)",
        f"- **Size Limit**: `{audit['max_bytes'] / 1024:.1f} KB` (`{audit['max_bytes']}` bytes)",
        f"- **Oversized Images**: `{len(audit['oversized'])}`",
        f"- **Missing WebP Siblings**: `{len(audit['missing_webp'])}`",
        "",
    ]
    if audit["oversized"]:
        lines.append("### Oversized Image Warnings")
        lines.append("| Image | Size (KB) | Limit (KB) |")
        lines.append("|---|---:|---:|")
        for item in audit["oversized"]:
            lines.append(
                f"| `{item['path']}` | {item['bytes'] / 1024:.1f} | {audit['max_bytes'] / 1024:.1f} |"
            )
        lines.append("")
    if audit["missing_webp"]:
        lines.append("### Missing WebP Variants")
        for item in audit["missing_webp"]:
            lines.append(f"- `{item}` (run `python scripts/optimize_images.py`)")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint for image optimization and CI size-budget checks."""
    parser = argparse.ArgumentParser(description="Optimize static images and check size budgets (#1140).")
    parser.add_argument("--static-dir", type=Path, default=DEFAULT_STATIC_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    parser.add_argument("--check", action="store_true", help="Audit image sizes without modifying files.")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_IMAGE_BYTES)
    parser.add_argument("--strict-size", action="store_true", help="Exit 1 if any image exceeds --max-bytes.")
    parser.add_argument("--verify-webp", action="store_true", help="Exit 1 if any raster image lacks a .webp sibling.")
    parser.add_argument("--summary-file", default=None)
    args = parser.parse_args(argv)

    if not args.check:
        payload = optimize_all_images(static_dir=args.static_dir, manifest_path=args.manifest)
        print(f"Optimized {len(payload['images'])} source raster image(s) -> {args.manifest}")
        return 0

    audit = audit_static_images(
        static_dir=args.static_dir,
        max_bytes=args.max_bytes,
        verify_webp=args.verify_webp,
    )
    summary = format_audit_summary(audit)
    print(summary)

    for item in audit["oversized"]:
        print(
            f"::warning file={item['path']}::Image exceeds {args.max_bytes} bytes "
            f"({item['bytes']} bytes)."
        )

    step_summary = args.summary_file or os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        try:
            with open(step_summary, "a", encoding="utf-8") as fh:
                fh.write("\n" + summary)
        except OSError:
            pass

    if args.strict_size and audit["oversized"]:
        return 1
    if args.verify_webp and audit["missing_webp"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
