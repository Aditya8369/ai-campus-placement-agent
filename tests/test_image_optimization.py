"""Tests for static image WebP/responsive generation, size budget CI check, and templates (#1140)."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent

import sys

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts import optimize_images as opt  # noqa: E402
from utils.image_optimizer import get_responsive_image_info  # noqa: E402


class TestImageOptimizationAndTemplates(unittest.TestCase):
    """Verify WebP/srcset generation, oversized-image warnings, and template img attributes."""

    def test_committed_static_images_have_webp_and_pass_size_budget(self) -> None:
        manifest_path = PROJECT_ROOT / "static" / "image_manifest.json"
        self.assertTrue(manifest_path.is_file(), "Missing static/image_manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertIn("/static/icons/icon-512x512.png", manifest.get("images", {}))

        rc = opt.main(["--check", "--max-bytes", "102400", "--strict-size", "--verify-webp"])
        self.assertEqual(rc, 0)

    def test_optimize_all_images_creates_webp_and_responsive_sizes_without_upscaling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_static = Path(tmp_dir) / "static"
            img_dir = tmp_static / "icons"
            img_dir.mkdir(parents=True)
            manifest_path = tmp_static / "image_manifest.json"

            # Create a 300x300 sample PNG (should generate 64w, 128w, 192w, and full 300w WebP, not 384w/512w)
            sample = img_dir / "hero.png"
            Image.new("RGBA", (300, 300), (37, 99, 235, 255)).save(sample, format="PNG")

            payload = opt.optimize_all_images(
                static_dir=tmp_static,
                manifest_path=manifest_path,
                widths=(64, 128, 192, 384, 512),
            )
            entry = payload["images"]["/static/icons/hero.png"]
            self.assertEqual(entry["width"], 300)
            self.assertEqual(entry["height"], 300)
            self.assertTrue((img_dir / "hero.webp").is_file())
            self.assertTrue((img_dir / "hero-64w.webp").is_file())
            self.assertTrue((img_dir / "hero-128w.webp").is_file())
            self.assertTrue((img_dir / "hero-192w.webp").is_file())
            self.assertFalse((img_dir / "hero-384w.webp").exists())
            self.assertFalse((img_dir / "hero-512w.webp").exists())

            # Helper resolves generated WebP srcset from temporary manifest
            info = get_responsive_image_info(
                "/static/icons/hero.png",
                static_dir=tmp_static,
                manifest_path=manifest_path,
            )
            self.assertTrue(info["is_picture"])
            self.assertIn("64w", info["webp_srcset"])
            self.assertIn("hero.webp 300w", info["webp_srcset"])
            self.assertEqual(info["width"], 300)
            self.assertEqual(info["height"], 300)

    def test_size_budget_audit_reports_oversized_images_and_fails_strict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_static = Path(tmp_dir) / "static"
            tmp_static.mkdir()
            big = tmp_static / "banner.png"
            Image.effect_noise((400, 400), 50).save(big, format="PNG")
            big_size = big.stat().st_size

            # Under generous budget -> passes
            self.assertEqual(
                opt.main(["--check", "--static-dir", str(tmp_static), "--max-bytes", str(big_size + 100), "--strict-size"]),
                0,
            )

            # Under tight budget -> warns cleanly in default warn-only CI mode (0) and fails under --strict-size (1)
            summary = Path(tmp_dir) / "step_summary.md"
            self.assertEqual(
                opt.main(
                    [
                        "--check",
                        "--static-dir",
                        str(tmp_static),
                        "--max-bytes",
                        "512",
                        "--summary-file",
                        str(summary),
                    ]
                ),
                0,
            )
            self.assertIn("Oversized Image Warnings", summary.read_text(encoding="utf-8"))
            self.assertEqual(
                opt.main(["--check", "--static-dir", str(tmp_static), "--max-bytes", "512", "--strict-size"]),
                1,
            )

    def test_responsive_helper_preserves_remote_urls_and_svgs(self) -> None:
        remote = get_responsive_image_info("https://cdn.example.edu/logo.png", 140, 28)
        self.assertFalse(remote["is_picture"])
        self.assertEqual(remote["src"], "https://cdn.example.edu/logo.png")

        svg = get_responsive_image_info("/static/icons/icon.svg", 28, 28)
        self.assertFalse(svg["is_picture"])

        local_icon = get_responsive_image_info("/static/icons/icon-512x512.png", 32, 32)
        self.assertTrue(local_icon["is_picture"])
        self.assertIn("/static/icons/icon-512x512-64w.webp 64w", local_icon["webp_srcset"])

    def test_templates_use_picture_dimensions_lazy_loading_and_alt_text(self) -> None:
        img_tag_re = re.compile(r"<img\b[^>]*>", re.IGNORECASE | re.DOTALL)
        for tpl in sorted((PROJECT_ROOT / "templates").rglob("*.html")):
            text = tpl.read_text(encoding="utf-8")
            for match in img_tag_re.finditer(text):
                tag = match.group(0)
                self.assertIn("alt=", tag, f"Image tag missing alt attribute in {tpl}")
                self.assertIn("width=", tag, f"Image tag missing width attribute in {tpl}")
                self.assertIn("height=", tag, f"Image tag missing height attribute in {tpl}")

        footer_icon = (PROJECT_ROOT / "templates" / "_footer_app_icon.html").read_text(encoding="utf-8")
        self.assertIn("<picture", footer_icon)
        self.assertIn('type="image/webp"', footer_icon)
        self.assertIn("srcset=", footer_icon)
        self.assertIn('loading="lazy"', footer_icon)

        brand_logo = (PROJECT_ROOT / "templates" / "_brand_logo.html").read_text(encoding="utf-8")
        self.assertIn("<picture", brand_logo)
        self.assertIn('type="image/webp"', brand_logo)

        gh_tpl = (PROJECT_ROOT / "templates" / "github_analyzer.html").read_text(encoding="utf-8")
        self.assertIn('loading="lazy"', gh_tpl)

        tfa_tpl = (PROJECT_ROOT / "templates" / "setup_two_factor.html").read_text(encoding="utf-8")
        self.assertIn('loading="lazy"', tfa_tpl)


if __name__ == "__main__":
    unittest.main()
