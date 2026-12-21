"""
White-Label Branding Configuration Service (#991)
==================================================
Loads and validates college branding configuration (product name, logo path,
primary colour, footer text) from environment variables or a JSON settings file.
Enforces image path safety, valid hex colours, safe fallbacks with warnings, and
WCAG AA contrast thresholds (>= 4.5:1 against white text/backgrounds).
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "static"
DEFAULT_CONFIG_CANDIDATES = (
    PROJECT_ROOT / "branding.json",
    PROJECT_ROOT / "config" / "branding.json",
)

DEFAULT_PRODUCT_NAME = "AI Campus Placement Agent"
DEFAULT_PRIMARY_COLOR = "#2563eb"
DEFAULT_FOOTER_TEXT = "© 2026 AI Campus Placement Agent. Built by Deepika Gandla."
MIN_CONTRAST_RATIO = 4.5

ALLOWED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".ico"}
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

_CACHED_KEY: Optional[Tuple[Any, ...]] = None
_CACHED_BRANDING: Optional[Dict[str, Any]] = None


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Parse a #RGB or #RRGGBB hex colour string into (R, G, B) integers."""
    cleaned = (hex_color or "").strip()
    if not _HEX_COLOR_RE.match(cleaned):
        raise ValueError(f"Invalid hex colour: {hex_color!r}")
    body = cleaned[1:]
    if len(body) == 3:
        body = "".join(ch * 2 for ch in body)
    return int(body[0:2], 16), int(body[2:4], 16), int(body[4:6], 16)


def normalize_hex_color(hex_color: str) -> str:
    """Normalize valid #RGB or #RRGGBB into lowercase #rrggbb."""
    r, g, b = _hex_to_rgb(hex_color)
    return f"#{r:02x}{g:02x}{b:02x}"


def _srgb_to_linear(channel_255: int) -> float:
    """Convert an 8-bit sRGB channel (0..255) into WCAG linear light."""
    c = channel_255 / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance (0.0 for black, 1.0 for white)."""
    r, g, b = _hex_to_rgb(hex_color)
    return (
        0.2126 * _srgb_to_linear(r)
        + 0.7152 * _srgb_to_linear(g)
        + 0.0722 * _srgb_to_linear(b)
    )


def contrast_ratio(color_a: str, color_b: str = "#ffffff") -> float:
    """Compute WCAG 2.1 contrast ratio between two hex colours (1.0 .. 21.0)."""
    lum_a = relative_luminance(color_a)
    lum_b = relative_luminance(color_b)
    lighter = max(lum_a, lum_b)
    darker = min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def _scale_rgb(rgb: Tuple[int, int, int], factor: float) -> str:
    """Scale RGB tuple toward black by factor in [0.0, 1.0] and format as #rrggbb."""
    r = max(0, min(255, int(round(rgb[0] * factor))))
    g = max(0, min(255, int(round(rgb[1] * factor))))
    b = max(0, min(255, int(round(rgb[2] * factor))))
    return f"#{r:02x}{g:02x}{b:02x}"


def _tint_rgb(rgb: Tuple[int, int, int], white_weight: float = 0.92) -> str:
    """Blend RGB toward white for accessible light secondary surfaces."""
    r = max(0, min(255, int(round(rgb[0] * (1.0 - white_weight) + 255 * white_weight))))
    g = max(0, min(255, int(round(rgb[1] * (1.0 - white_weight) + 255 * white_weight))))
    b = max(0, min(255, int(round(rgb[2] * (1.0 - white_weight) + 255 * white_weight))))
    return f"#{r:02x}{g:02x}{b:02x}"


def validate_primary_color(
    raw_color: Optional[str],
    min_contrast: float = MIN_CONTRAST_RATIO,
    adjust_low_contrast: bool = True,
    warnings: Optional[List[str]] = None,
) -> Tuple[str, bool, float]:
    """
    Validate a primary colour and enforce WCAG AA contrast (>= 4.5:1 against white).

    Returns:
        (resolved_hex, was_adjusted, contrast_vs_white)
    """
    warn_list = warnings if warnings is not None else []
    if raw_color is None or not str(raw_color).strip():
        return DEFAULT_PRIMARY_COLOR, False, round(contrast_ratio(DEFAULT_PRIMARY_COLOR), 2)

    candidate_str = str(raw_color).strip()
    try:
        normalized = normalize_hex_color(candidate_str)
    except ValueError:
        msg = (
            f"Invalid primary colour {candidate_str!r}; falling back to default "
            f"{DEFAULT_PRIMARY_COLOR}."
        )
        logger.warning(msg)
        warn_list.append(msg)
        return DEFAULT_PRIMARY_COLOR, False, round(contrast_ratio(DEFAULT_PRIMARY_COLOR), 2)

    ratio = contrast_ratio(normalized, "#ffffff")
    if ratio >= min_contrast:
        return normalized, False, round(ratio, 2)

    if not adjust_low_contrast:
        msg = (
            f"Low-contrast primary colour {normalized} ({ratio:.2f}:1 < {min_contrast:.1f}:1); "
            f"falling back to default {DEFAULT_PRIMARY_COLOR}."
        )
        logger.warning(msg)
        warn_list.append(msg)
        return DEFAULT_PRIMARY_COLOR, False, round(contrast_ratio(DEFAULT_PRIMARY_COLOR), 2)

    # Adjust brightness downward while preserving hue until WCAG AA threshold is met
    rgb = _hex_to_rgb(normalized)
    low, high = 0.0, 1.0
    best_hex = "#000000"
    for _ in range(24):
        mid = (low + high) / 2.0
        scaled_hex = _scale_rgb(rgb, mid)
        if contrast_ratio(scaled_hex, "#ffffff") >= min_contrast:
            best_hex = scaled_hex
            low = mid
        else:
            high = mid

    adjusted_ratio = contrast_ratio(best_hex, "#ffffff")
    msg = (
        f"Low-contrast primary colour {normalized} ({ratio:.2f}:1 < {min_contrast:.1f}:1); "
        f"darkened to {best_hex} ({adjusted_ratio:.2f}:1) for accessibility."
    )
    logger.warning(msg)
    warn_list.append(msg)
    return best_hex, True, round(adjusted_ratio, 2)


def validate_logo_path(
    raw_logo: Optional[str],
    static_dir: Path = DEFAULT_STATIC_DIR,
    warnings: Optional[List[str]] = None,
) -> Optional[str]:
    """
    Validate a configured logo path or HTTPS image URL safely.
    Local paths must resolve inside static_dir and point to an existing allowed image file.
    Invalid values fall back to None with a logged warning.
    """
    warn_list = warnings if warnings is not None else []
    if raw_logo is None or not str(raw_logo).strip():
        return None

    cleaned = str(raw_logo).strip()
    lower = cleaned.lower()

    if (
        ".." in cleaned
        or "\\" in cleaned
        or lower.startswith(("javascript:", "data:", "vbscript:", "file:"))
    ):
        msg = f"Unsafe branding logo path {cleaned!r}; falling back to default icon."
        logger.warning(msg)
        warn_list.append(msg)
        return None

    if lower.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        ext = os.path.splitext(parsed.path)[1].lower()
        if parsed.scheme != "https" or not parsed.netloc or ext not in ALLOWED_LOGO_EXTENSIONS:
            msg = (
                f"Invalid or insecure remote logo URL {cleaned!r} (requires https:// and "
                f"allowed extension {sorted(ALLOWED_LOGO_EXTENSIONS)}); falling back to default icon."
            )
            logger.warning(msg)
            warn_list.append(msg)
            return None
        return cleaned

    if "?" in cleaned or "#" in cleaned:
        msg = f"Invalid query/fragment in local logo path {cleaned!r}; falling back to default icon."
        logger.warning(msg)
        warn_list.append(msg)
        return None

    rel = cleaned.lstrip("/")
    if rel.startswith("static/"):
        rel = rel[len("static/"):]

    ext = os.path.splitext(rel)[1].lower()
    if ext not in ALLOWED_LOGO_EXTENSIONS:
        msg = (
            f"Unsupported logo image extension for {cleaned!r}; falling back to default icon."
        )
        logger.warning(msg)
        warn_list.append(msg)
        return None

    try:
        static_root = static_dir.resolve()
        candidate = (static_root / rel).resolve()
        if os.path.commonpath([str(static_root), str(candidate)]) != str(static_root):
            raise ValueError("Path escapes static directory")
        if not candidate.is_file():
            raise FileNotFoundError(f"Logo file not found: {candidate}")
    except Exception as exc:
        msg = f"Invalid local logo path {cleaned!r} ({exc}); falling back to default icon."
        logger.warning(msg)
        warn_list.append(msg)
        return None

    return f"/static/{rel}"


def _read_settings_file(
    config_path: Optional[str] = None,
    warnings: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Load branding JSON settings file if explicitly configured or present on disk."""
    warn_list = warnings if warnings is not None else []
    env_path = os.getenv("BRANDING_CONFIG_PATH", "").strip()
    target_path: Optional[Path] = None

    if config_path:
        target_path = Path(config_path)
    elif env_path:
        target_path = Path(env_path)
    else:
        for candidate in DEFAULT_CONFIG_CANDIDATES:
            if candidate.is_file():
                target_path = candidate
                break

    if target_path is None:
        return {}

    if not target_path.is_file():
        if config_path or env_path:
            msg = f"Branding configuration file not found at {target_path}; using defaults."
            logger.warning(msg)
            warn_list.append(msg)
        return {}

    try:
        with open(target_path, "r", encoding="utf-8") as fh:
            parsed = json.load(fh)
        if not isinstance(parsed, dict):
            raise ValueError("Root JSON value must be an object.")
        return parsed
    except Exception as exc:
        msg = f"Failed to parse branding configuration file {target_path}: {exc}; using defaults."
        logger.warning(msg)
        warn_list.append(msg)
        return {}


def load_branding_config(
    config_path: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    static_dir: Path = DEFAULT_STATIC_DIR,
    adjust_low_contrast: bool = True,
) -> Dict[str, Any]:
    """
    Resolve white-label college branding configuration from settings file + env vars.
    Environment variables override settings file keys when both are present.
    """
    warnings: List[str] = []
    environ = env if env is not None else os.environ
    file_cfg = _read_settings_file(config_path=config_path, warnings=warnings)

    raw_name = (
        environ.get("BRAND_PRODUCT_NAME")
        or environ.get("APP_BRAND_NAME")
        or file_cfg.get("product_name")
        or ""
    )
    cleaned_name = str(raw_name).strip()
    if raw_name and not cleaned_name:
        cleaned_name = DEFAULT_PRODUCT_NAME
    if len(cleaned_name) > 80:
        msg = "Configured BRAND_PRODUCT_NAME exceeds 80 characters; truncating safely."
        logger.warning(msg)
        warnings.append(msg)
        cleaned_name = cleaned_name[:80].strip()

    product_name = cleaned_name or DEFAULT_PRODUCT_NAME

    raw_logo = (
        environ.get("BRAND_LOGO_PATH")
        or file_cfg.get("logo_path")
        or None
    )
    logo_path = validate_logo_path(raw_logo, static_dir=static_dir, warnings=warnings)

    raw_color = (
        environ.get("BRAND_PRIMARY_COLOR")
        or environ.get("BRAND_PRIMARY_COLOUR")
        or file_cfg.get("primary_color")
        or file_cfg.get("primary_colour")
        or None
    )
    primary_color, color_adjusted, color_contrast = validate_primary_color(
        raw_color,
        min_contrast=MIN_CONTRAST_RATIO,
        adjust_low_contrast=adjust_low_contrast,
        warnings=warnings,
    )

    rgb = _hex_to_rgb(primary_color)
    primary_dark = _scale_rgb(rgb, 0.80)
    secondary_light = _tint_rgb(rgb, 0.92)
    primary_rgb = f"{rgb[0]}, {rgb[1]}, {rgb[2]}"

    raw_footer = (
        environ.get("BRAND_FOOTER_TEXT")
        or file_cfg.get("footer_text")
        or ""
    )
    cleaned_footer = str(raw_footer).strip()
    if cleaned_footer:
        footer_text = cleaned_footer[:200]
    elif product_name != DEFAULT_PRODUCT_NAME:
        footer_text = f"© 2026 {product_name}. All rights reserved."
    else:
        footer_text = DEFAULT_FOOTER_TEXT

    raw_short_name = str(
        environ.get("BRAND_SHORT_NAME") or file_cfg.get("short_name") or ""
    ).strip()
    if raw_short_name:
        short_name = raw_short_name
    elif product_name == DEFAULT_PRODUCT_NAME:
        short_name = "AI Campus"
    elif len(product_name) <= 24:
        short_name = product_name
    else:
        short_name = product_name[:24].rsplit(" ", 1)[0].strip() or product_name[:24]

    return {
        "product_name": product_name,
        "short_name": short_name,
        "logo_path": logo_path,
        "primary_color": primary_color,
        "primary_dark": primary_dark,
        "secondary_light": secondary_light,
        "primary_rgb": primary_rgb,
        "footer_text": footer_text,
        "color_adjusted": color_adjusted,
        "contrast_ratio": color_contrast,
        "warnings": warnings,
    }


def _branding_cache_key() -> Tuple[Any, ...]:
    """Build cache key from relevant env vars and active settings file mtime."""
    env_keys = (
        "BRANDING_CONFIG_PATH",
        "BRAND_PRODUCT_NAME",
        "APP_BRAND_NAME",
        "BRAND_SHORT_NAME",
        "BRAND_LOGO_PATH",
        "BRAND_PRIMARY_COLOR",
        "BRAND_PRIMARY_COLOUR",
        "BRAND_FOOTER_TEXT",
    )
    env_sig = tuple((k, os.environ.get(k, "")) for k in env_keys)
    cfg_path = os.environ.get("BRANDING_CONFIG_PATH", "").strip()
    mtime: Optional[float] = None
    if cfg_path and os.path.isfile(cfg_path):
        mtime = os.path.getmtime(cfg_path)
    else:
        for candidate in DEFAULT_CONFIG_CANDIDATES:
            if candidate.is_file():
                mtime = candidate.stat().st_mtime
                break
    return env_sig, mtime


def get_branding_config(force_reload: bool = False) -> Dict[str, Any]:
    """Return cached branding configuration, reloading automatically on env/file changes."""
    global _CACHED_BRANDING, _CACHED_KEY
    key = _branding_cache_key()
    if force_reload or _CACHED_BRANDING is None or _CACHED_KEY != key:
        _CACHED_BRANDING = load_branding_config()
        _CACHED_KEY = key
    return _CACHED_BRANDING


def reload_branding_config(
    config_path: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    static_dir: Path = DEFAULT_STATIC_DIR,
) -> Dict[str, Any]:
    """Force reload of active branding configuration (helpful in tests or config updates)."""
    global _CACHED_BRANDING, _CACHED_KEY
    _CACHED_BRANDING = load_branding_config(
        config_path=config_path,
        env=env,
        static_dir=static_dir,
    )
    _CACHED_KEY = _branding_cache_key() if env is None and config_path is None else None
    return _CACHED_BRANDING
