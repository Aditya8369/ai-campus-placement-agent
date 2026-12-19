"""
Subresource Integrity (SRI) Validator (#648, #2064)
===================================================
Audits templates for external <script> and <link rel="stylesheet"> tags.
Enforces:
1. Every external CDN resource is pinned to an exact version (no unpinned / latest).
2. Every external CDN resource defines a valid SRI integrity hash (sha256/sha384/sha512)
   that matches known pinned asset digests when cataloged.
3. Every external CDN resource defines crossorigin="anonymous".
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Tuple


SRI_HASH_PATTERN = re.compile(
    r'integrity=["\'](sha(?:256|384|512)-[A-Za-z0-9+/=]+)["\']',
    re.IGNORECASE,
)
CROSSORIGIN_PATTERN = re.compile(r'crossorigin=["\']anonymous["\']', re.IGNORECASE)
UNPINNED_PATTERNS = [
    re.compile(r'/latest/', re.IGNORECASE),
    re.compile(r'@latest\b', re.IGNORECASE),
    re.compile(r'@\d+/(?![\d.])', re.IGNORECASE),  # e.g. @5/ instead of @5.35.1/
    re.compile(r'/chart\.js(?![@\d])', re.IGNORECASE),  # unversioned chart.js
]

# Known pinned third-party CDN assets and their exact SHA-384 integrity digests
KNOWN_CDN_SRI_HASHES: Dict[str, str] = {
    "https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css": (
        "sha384-9ndCyUaIbzAi2FUVXJi0CjmCapSmO7SnpJef0486qhLnuZ2cdeRhO02iuK6FUUVM"
    ),
    "https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js": (
        "sha384-geWF76RCwLtnZ8qwWowPQNguL3RmwHVBC9FhGdlKrxdiJJigb/j/68SIy3Te4Bkz"
    ),
    "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css": (
        "sha384-iw3OoTErCYJJB9mCa8LNS2hbsQ7M3C0EpIsO/H5+EGAkPGc6rk+V8i04oW/K5xq0"
    ),
    "https://cdn.jsdelivr.net/npm/chart.js@4.6.1/dist/chart.umd.min.js": (
        "sha384-Emf5ZVIUiarAdhkgtqK+5/Z5qIvM6QoVrS+qAVtfyZVuD5lIHrac0me485+Antp0"
    ),
    "https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js": (
        "sha384-0GrsyTQc9Oqd8h+b2dbc4XdR2T/DYpy0tLNNstyx+LBMUyiBbcWPbEs9aRmUcaxD"
    ),
    "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.35.1/swagger-ui-bundle.js": (
        "sha384-J5eKRXKO1KzUTPkO0GRmGH2WEYUg6SSZlufilxvTwI6nmhLumjNWFMby3QQnyobZ"
    ),
    "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.35.1/swagger-ui-standalone-preset.js": (
        "sha384-My2aDM4r2Mbm3ybHcubKm9O9U8FEjvF/O5nGvE9YK5dzqOTbWEKa79RPJ1krdMaF"
    ),
    "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.35.1/swagger-ui.css": (
        "sha384-WlYgdmXYOOBWL5apwjDEZwN+U3HmXSSu5R6V5aGxEcf7z+KuRNwBhoxKVN1i3D5I"
    ),
    "https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.45.0/min/vs/loader.min.js": (
        "sha384-UcP5/iVWyRzIhnVjcB2o9W1eoYKL5fAhHTRzvFZg8ctOsoAoDeBQyQuyIk+BJ/nh"
    ),
}

# Vendor-operated live anti-bot CAPTCHA endpoints rotate challenge code frequently
# and explicitly prohibit static SRI hashes (governed by strict CSP origins instead).
SRI_EXEMPT_SECURITY_WIDGET_URLS: FrozenSet[str] = frozenset(
    {
        "https://challenges.cloudflare.com/turnstile/v0/api.js",
        "https://js.hcaptcha.com/1/api.js",
    }
)


def is_external_url(url: str) -> bool:
    """Returns True if the URL targets an external origin."""
    return url.startswith(("http://", "https://", "//"))


def is_version_pinned(url: str) -> Tuple[bool, str]:
    """
    Validates whether an external resource URL has an exact pinned version.
    Returns (pinned, reason_if_unpinned).
    """
    for pat in UNPINNED_PATTERNS:
        if pat.search(url):
            return False, f"URL uses floating/unpinned tag matching pattern '{pat.pattern}'."

    # Look for version numbers like @1.2.3, /1.2.3/, /v1.2.3/
    has_version = bool(
        re.search(r'[@/v]\d+\.\d+(?:\.\d+)?', url, re.IGNORECASE)
        or re.search(r'/\d+\.\d+\.\d+/', url)
    )

    if not has_version:
        return False, "URL lacks an explicit semantic version (e.g. @x.y.z or /x.y.z/)."

    return True, ""


def check_tag_sri(tag: str, url: str) -> List[str]:
    """
    Checks an external HTML tag for SRI integrity, crossorigin, and version pinning.
    Returns a list of error messages (empty if compliant).
    """
    if url in SRI_EXEMPT_SECURITY_WIDGET_URLS:
        return []

    errors: List[str] = []

    # 1. Integrity attribute
    integrity_match = SRI_HASH_PATTERN.search(tag)
    if not integrity_match:
        errors.append("Missing or malformed 'integrity' attribute (expected sha256-, sha384-, or sha512-).")
    else:
        expected_hash = KNOWN_CDN_SRI_HASHES.get(url)
        actual_hash = integrity_match.group(1)
        if expected_hash and actual_hash != expected_hash:
            errors.append(
                f"Mismatched 'integrity' hash for {url}: got {actual_hash}, expected {expected_hash}."
            )

    # 2. Crossorigin attribute
    crossorigin_match = CROSSORIGIN_PATTERN.search(tag)
    if not crossorigin_match:
        errors.append("Missing required 'crossorigin=\"anonymous\"' attribute.")

    # 3. Pinned version
    pinned, reason = is_version_pinned(url)
    if not pinned:
        errors.append(f"Unpinned resource version: {reason}")

    return errors


def scan_template_content(content: str, filename: str = "template.html") -> List[Dict[str, Any]]:
    """
    Scans HTML template content for external scripts and stylesheets.
    Returns list of violation dictionaries.
    """
    violations: List[Dict[str, Any]] = []

    # 1. Scan <script> tags
    for match in re.finditer(r'<script\b([^>]*)>', content, re.IGNORECASE):
        tag = match.group(0)
        src_match = re.search(r'src=["\']([^"\']+)["\']', tag, re.IGNORECASE)
        if src_match:
            src = src_match.group(1).strip()
            if is_external_url(src):
                errors = check_tag_sri(tag, src)
                if errors:
                    violations.append({
                        "file": filename,
                        "type": "script",
                        "url": src,
                        "tag": tag,
                        "errors": errors,
                    })

    # 2. Scan <link> tags
    for match in re.finditer(r'<link\b([^>]*)>', content, re.IGNORECASE):
        tag = match.group(0)
        href_match = re.search(r'href=["\']([^"\']+)["\']', tag, re.IGNORECASE)
        rel_match = re.search(r'rel=["\']([^"\']+)["\']', tag, re.IGNORECASE)
        rel = rel_match.group(1).lower() if rel_match else ""

        if href_match:
            href = href_match.group(1).strip()
            # Only stylesheet links require SRI; preconnect/dns-prefetch/icon do not execute CSS/code
            if is_external_url(href) and ("stylesheet" in rel or not rel):
                errors = check_tag_sri(tag, href)
                if errors:
                    violations.append({
                        "file": filename,
                        "type": "stylesheet",
                        "url": href,
                        "tag": tag,
                        "errors": errors,
                    })

    return violations


def scan_templates_directory(
    directory: str | Path = "templates"
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Recursively scans all .html files in directory.
    Returns (violations, stats).
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        return [], {"scanned_files": 0, "external_tags": 0, "violations": 0}

    all_violations: List[Dict[str, Any]] = []
    scanned_files = 0
    external_tags = 0

    for html_file in sorted(dir_path.rglob("*.html")):
        scanned_files += 1
        content = html_file.read_text(encoding="utf-8", errors="ignore")

        # Count total external tags
        for _ in re.finditer(
            r'<(?:script|link)\b[^>]*(?:src|href)=["\'](https?://[^"\']+|//[^"\']+)["\'][^>]*>',
            content,
            re.IGNORECASE,
        ):
            external_tags += 1

        rel_path = str(html_file.relative_to(dir_path))
        violations = scan_template_content(content, filename=rel_path)
        all_violations.extend(violations)

    stats = {
        "scanned_files": scanned_files,
        "external_tags": external_tags,
        "violations": len(all_violations),
    }
    return all_violations, stats


def main() -> int:
    """CLI runner for CI checks."""
    parser = argparse.ArgumentParser(description="Validate Subresource Integrity (SRI) on template tags.")
    parser.add_argument("--templates", default="templates", help="Path to templates directory")
    args = parser.parse_args()

    print("======================================================================")
    print("  AI Campus Placement Agent - Subresource Integrity (SRI) Audit")
    print("======================================================================")

    violations, stats = scan_templates_directory(args.templates)
    print(f"Scanned {stats['scanned_files']} templates containing {stats['external_tags']} external tags.")

    if violations:
        print(f"\n[FAIL] Found {len(violations)} subresource integrity violation(s):")
        for v in violations:
            print(f"\n  File: {v['file']} ({v['type']})")
            print(f"  URL : {v['url']}")
            for err in v["errors"]:
                print(f"    - {err}")
            print(f"  Tag : {v['tag']}")
        print("\nAll external resources must be pinned to exact versions with integrity and crossorigin attributes.")
        print("See CONTRIBUTING.md for instructions on generating SRI hashes.")
        return 1

    print(
        f"[PASS] All {stats['external_tags']} external scripts and stylesheets are protected "
        "with valid SRI hashes and exact version pins."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
