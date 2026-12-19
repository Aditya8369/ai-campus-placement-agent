"""
Offline CycloneDX 1.5 SBOM Generator (#2231)
============================================
Generates a CycloneDX 1.5 JSON Software Bill of Materials (`sbom.cdx.json`)
from the repository's pinned dependencies in ``requirements-lock.txt`` (and
``requirements.txt``), without requiring network access. Installed local package
metadata (``importlib.metadata``) is optionally used offline to enrich license
fields when available in the current environment.

Usage:
  python scripts/generate_sbom.py --output sbom.cdx.json --validate
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import sys
import tomllib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.lockfile_validator import parse_lockfile, parse_requirements

CYCLONEDX_SCHEMA_URI = "http://cyclonedx.org/schema/bom-1.5.schema.json"
CYCLONEDX_SPEC_VERSION = "1.5"

# Development, testing, and linting packages omitted from runtime-only SBOMs by default.
DEV_TOOL_PACKAGES = frozenset(
    {
        "bandit",
        "black",
        "coverage",
        "flake8",
        "hypothesis",
        "isort",
        "mypy",
        "pip-audit",
        "pip-tools",
        "pre-commit",
        "pytest",
        "pytest-cov",
        "ruff",
        "safety",
    }
)


def _normalize_pkg_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name or "")).lower().strip("-")


def _read_project_metadata(pyproject_path: Optional[Path] = None) -> Dict[str, str]:
    path = pyproject_path or (REPO_ROOT / "pyproject.toml")
    defaults = {
        "name": "ai-campus-placement-agent",
        "version": "1.0.0",
        "license": "MIT",
        "description": "AI Campus Placement Agent",
    }
    if not path.is_file():
        return defaults
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
        proj = parsed.get("project") or {}
        lic_obj = proj.get("license")
        lic_name = (
            lic_obj.get("text")
            if isinstance(lic_obj, dict)
            else (str(lic_obj) if lic_obj else defaults["license"])
        )
        return {
            "name": str(proj.get("name") or defaults["name"]),
            "version": str(proj.get("version") or defaults["version"]),
            "license": str(lic_name or defaults["license"]),
            "description": str(proj.get("description") or defaults["description"]),
        }
    except Exception:
        return defaults


def _lookup_installed_license(pkg_name: str, expected_version: str) -> Optional[str]:
    """Read license metadata from the local Python environment without network access."""
    candidates = (pkg_name, _normalize_pkg_name(pkg_name), pkg_name.replace("-", "_"))
    for cand in candidates:
        try:
            dist = importlib.metadata.distribution(cand)
        except importlib.metadata.PackageNotFoundError:
            continue
        except Exception:
            continue
        if dist.version != expected_version:
            continue
        meta = dist.metadata
        spdx = meta.get("License-Expression") or meta.get("License")
        if spdx and spdx.strip() and spdx.strip().upper() != "UNKNOWN":
            return spdx.strip().splitlines()[0][:120]
    return None


def _build_component(
    name: str,
    version: str,
    raw_hashes: List[str],
    *,
    scope: str = "required",
    enrich_from_env: bool = True,
) -> Dict[str, Any]:
    norm_name = _normalize_pkg_name(name)
    purl = f"pkg:pypi/{norm_name}@{version}"

    sha256_entries = []
    for item in raw_hashes:
        digest = str(item).replace("--hash=sha256:", "").strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", digest):
            sha256_entries.append({"alg": "SHA-256", "content": digest})

    component: Dict[str, Any] = {
        "type": "library",
        "bom-ref": purl,
        "name": name,
        "version": version,
        "scope": scope,
        "purl": purl,
    }
    if sha256_entries:
        component["hashes"] = sha256_entries

    if enrich_from_env:
        lic = _lookup_installed_license(name, version)
        if lic:
            component["licenses"] = [{"license": {"name": lic}}]

    return component


def generate_cyclonedx_sbom(
    *,
    lockfile_path: Optional[Path] = None,
    requirements_path: Optional[Path] = None,
    pyproject_path: Optional[Path] = None,
    release_version: Optional[str] = None,
    include_dev: bool = False,
    enrich_from_env: bool = True,
    deterministic: bool = False,
) -> Dict[str, Any]:
    """
    Build a CycloneDX 1.5 BOM dictionary from pinned lockfile dependencies.

    Reads ``requirements-lock.txt`` and ``requirements.txt`` locally with zero
    network requests.
    """
    lock_path = lockfile_path or (REPO_ROOT / "requirements-lock.txt")
    req_path = requirements_path or (REPO_ROOT / "requirements.txt")
    if not lock_path.is_file():
        raise FileNotFoundError(f"Lockfile not found: {lock_path}")

    locked_entries = parse_lockfile(lock_path)
    if not locked_entries:
        raise ValueError(f"No pinned package entries found in {lock_path}")

    req_names = {_normalize_pkg_name(n) for n in parse_requirements(req_path)} if req_path.is_file() else set()
    proj = _read_project_metadata(pyproject_path)
    app_version = (release_version or "").strip().lstrip("v") or proj["version"]
    root_bom_ref = f"pkg:generic/{proj['name']}@{app_version}"

    components: List[Dict[str, Any]] = []
    dependency_refs: List[str] = []

    for norm_key in sorted(locked_entries.keys()):
        entry = locked_entries[norm_key]
        is_dev = norm_key in DEV_TOOL_PACKAGES
        if is_dev and not include_dev:
            continue

        scope = "optional" if is_dev else "required"
        pkg_name = str(entry["name"])
        pkg_version = str(entry["version"])
        raw_hashes = [str(h) for h in (entry.get("hashes") or [])]

        comp = _build_component(
            pkg_name,
            pkg_version,
            raw_hashes,
            scope=scope,
            enrich_from_env=enrich_from_env,
        )
        comp_props = [{"name": "dependency:classification", "value": "development" if is_dev else "runtime"}]
        if req_names and norm_key in req_names:
            comp_props.append({"name": "dependency:direct", "value": "true"})
        comp["properties"] = comp_props

        components.append(comp)
        dependency_refs.append(comp["bom-ref"])

    if not components:
        raise ValueError("No runtime dependencies were selected from lockfile.")

    timestamp = (
        "1970-01-01T00:00:00+00:00"
        if deterministic
        else datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    )
    seed_str = f"{proj['name']}@{app_version}"
    serial_number = (
        f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, seed_str)}"
        if deterministic
        else f"urn:uuid:{uuid.uuid4()}"
    )

    return {
        "$schema": CYCLONEDX_SCHEMA_URI,
        "bomFormat": "CycloneDX",
        "specVersion": CYCLONEDX_SPEC_VERSION,
        "serialNumber": serial_number,
        "version": 1,
        "metadata": {
            "timestamp": timestamp,
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "name": "ai-campus-placement-agent-sbom-generator",
                        "version": "1.0.0",
                    }
                ]
            },
            "component": {
                "type": "application",
                "bom-ref": root_bom_ref,
                "name": proj["name"],
                "version": app_version,
                "description": proj["description"],
                "licenses": [{"license": {"id": proj["license"]}}],
            },
        },
        "components": components,
        "dependencies": [
            {
                "ref": root_bom_ref,
                "dependsOn": dependency_refs,
            }
        ],
    }


def validate_cyclonedx_sbom(
    bom: Dict[str, Any],
    *,
    lockfile_path: Optional[Path] = None,
    requirements_path: Optional[Path] = None,
    include_dev: bool = False,
) -> List[str]:
    """Validate CycloneDX 1.5 structure and verify coverage of pinned runtime dependencies."""
    errors: List[str] = []

    if bom.get("bomFormat") != "CycloneDX":
        errors.append(f"bomFormat must be 'CycloneDX', got {bom.get('bomFormat')!r}")
    if bom.get("specVersion") != CYCLONEDX_SPEC_VERSION:
        errors.append(f"specVersion must be {CYCLONEDX_SPEC_VERSION!r}, got {bom.get('specVersion')!r}")
    if not str(bom.get("serialNumber", "")).startswith("urn:uuid:"):
        errors.append("serialNumber must be a valid urn:uuid URN.")

    meta = bom.get("metadata") or {}
    root_comp = meta.get("component") or {}
    if not root_comp.get("name") or not root_comp.get("version"):
        errors.append("metadata.component must define non-empty name and version.")

    components = bom.get("components")
    if not isinstance(components, list) or not components:
        errors.append("components must be a non-empty list.")
        return errors

    comp_map: Dict[str, Dict[str, Any]] = {}
    for comp in components:
        name = comp.get("name")
        version = comp.get("version")
        purl = comp.get("purl")
        if not name or not version or not purl:
            errors.append(f"Component missing name, version, or purl: {comp!r}")
            continue
        comp_map[_normalize_pkg_name(name)] = comp

    lock_path = lockfile_path or (REPO_ROOT / "requirements-lock.txt")
    req_path = requirements_path or (REPO_ROOT / "requirements.txt")
    if lock_path.is_file():
        locked = parse_lockfile(lock_path)
        expected_runtime = {
            k: v
            for k, v in locked.items()
            if include_dev or k not in DEV_TOOL_PACKAGES
        }
        for norm_key, entry in expected_runtime.items():
            if norm_key not in comp_map:
                errors.append(f"Missing pinned dependency in SBOM: {entry['name']}=={entry['version']}")
            elif comp_map[norm_key].get("version") != entry["version"]:
                errors.append(
                    f"Version mismatch for {entry['name']}: expected {entry['version']}, got {comp_map[norm_key].get('version')}"
                )
    if req_path.is_file():
        for req_name in parse_requirements(req_path):
            norm_req = _normalize_pkg_name(req_name)
            if not include_dev and norm_req in DEV_TOOL_PACKAGES:
                continue
            if norm_req not in comp_map:
                errors.append(f"Runtime requirement missing from SBOM: {req_name}")

    return errors


def write_sbom_file(
    output_path: Path,
    bom: Dict[str, Any],
    *,
    write_checksum: bool = True,
) -> Tuple[Path, Optional[Path]]:
    """Write SBOM JSON and optional ``.sha256`` checksum file to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(bom, indent=2, sort_keys=False) + "\n"
    output_path.write_text(rendered, encoding="utf-8")

    checksum_path: Optional[Path] = None
    if write_checksum:
        digest = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
        checksum_path = output_path.with_name(f"{output_path.name}.sha256")
        checksum_path.write_text(f"{digest}  {output_path.name}\n", encoding="utf-8")

    return output_path, checksum_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate an offline CycloneDX 1.5 SBOM from requirements-lock.txt"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "dist" / "sbom.cdx.json",
        help="Output file path for the CycloneDX JSON SBOM (default: dist/sbom.cdx.json)",
    )
    parser.add_argument(
        "--lockfile",
        type=Path,
        default=REPO_ROOT / "requirements-lock.txt",
        help="Path to pinned requirements-lock.txt",
    )
    parser.add_argument(
        "--requirements",
        type=Path,
        default=REPO_ROOT / "requirements.txt",
        help="Path to requirements.txt",
    )
    parser.add_argument(
        "--release-version",
        default="",
        help="Override application version recorded in metadata.component.version",
    )
    parser.add_argument(
        "--include-dev",
        action="store_true",
        help="Include dev/test dependencies from requirements-lock.txt with scope='optional'",
    )
    parser.add_argument(
        "--deterministic",
        action="store_true",
        help="Use deterministic timestamp and UUIDv5 serialNumber for reproducible builds",
    )
    parser.add_argument(
        "--no-checksum",
        action="store_true",
        help="Skip writing companion .sha256 checksum file",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate generated SBOM against CycloneDX 1.5 requirements and lockfile entries",
    )
    args = parser.parse_args(argv)

    bom = generate_cyclonedx_sbom(
        lockfile_path=args.lockfile,
        requirements_path=args.requirements,
        release_version=args.release_version or None,
        include_dev=args.include_dev,
        deterministic=args.deterministic,
    )

    if args.validate:
        errors = validate_cyclonedx_sbom(
            bom,
            lockfile_path=args.lockfile,
            requirements_path=args.requirements,
            include_dev=args.include_dev,
        )
        if errors:
            for err in errors:
                print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    out_file, sha_file = write_sbom_file(
        args.output,
        bom,
        write_checksum=not args.no_checksum,
    )
    print(
        f"Generated CycloneDX {CYCLONEDX_SPEC_VERSION} SBOM ({len(bom['components'])} components) -> {out_file}"
    )
    if sha_file:
        print(f"Wrote SHA-256 checksum -> {sha_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
