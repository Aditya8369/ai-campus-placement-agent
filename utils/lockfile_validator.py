"""Validator ensuring runtime pin and hashed lockfile stay in sync with requirements.txt (#2066)."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from typing import Dict, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parent.parent
_REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)")
_LOCK_ENTRY_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)==([^\s\\]+)")
_HASH_RE = re.compile(r"--hash=sha256:[0-9a-fA-F]{64}\b")
_ANY_HASH_TOKEN_RE = re.compile(r"--hash=\S+")


def _norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(req_path: Path) -> List[str]:
    """Extract top-level package names declared in ``requirements.txt``."""
    names: List[str] = []
    for raw_line in req_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = _REQ_NAME_RE.match(line)
        if m:
            names.append(m.group(1))
    return names


def _parse_lockfile_with_errors(lock_path: Path) -> Tuple[Dict[str, Dict[str, object]], List[str]]:
    """Parse ``requirements-lock.txt`` and report malformed/unpinned/unhashed lines."""
    entries: Dict[str, Dict[str, object]] = {}
    parse_errors: List[str] = []
    current_key: Optional[str] = None

    for lineno, raw_line in enumerate(lock_path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.split("#", 1)[0].strip()
        if not stripped:
            continue

        m = _LOCK_ENTRY_RE.match(stripped)
        if m:
            current_key = _norm_pkg(m.group(1))
            if current_key in entries:
                parse_errors.append(
                    f"Duplicate lockfile entry for '{m.group(1)}' on line {lineno}."
                )
            valid_hashes = _HASH_RE.findall(stripped)
            all_hash_tokens = _ANY_HASH_TOKEN_RE.findall(stripped)
            if len(valid_hashes) != len(all_hash_tokens):
                parse_errors.append(
                    f"Malformed --hash digest for '{m.group(1)}' on line {lineno} (expected sha256:<64 hex chars>)."
                )
            entries[current_key] = {
                "name": m.group(1),
                "version": m.group(2),
                "hashes": list(valid_hashes),
            }
        elif stripped.startswith("--hash="):
            if current_key is None:
                parse_errors.append(f"Orphan --hash line on line {lineno} with no preceding package pin.")
                continue
            valid_hashes = _HASH_RE.findall(stripped)
            all_hash_tokens = _ANY_HASH_TOKEN_RE.findall(stripped)
            if not valid_hashes or len(valid_hashes) != len(all_hash_tokens):
                parse_errors.append(
                    f"Malformed --hash digest on line {lineno} (expected --hash=sha256:<64 hex chars>)."
                )
            else:
                entries[current_key]["hashes"].extend(valid_hashes)  # type: ignore[union-attr]
        elif stripped.startswith("-"):
            continue
        else:
            parse_errors.append(
                f"Unpinned or invalid lockfile requirement on line {lineno}: '{stripped}' (expected '<pkg>==<ver>')."
            )
            current_key = None

    for key, info in entries.items():
        if not info["hashes"]:
            parse_errors.append(
                f"Lockfile entry '{info['name']}=={info['version']}' has no --hash=sha256:... verification hashes."
            )

    return entries, parse_errors


def parse_lockfile(lock_path: Path) -> Dict[str, Dict[str, object]]:
    """Parse ``requirements-lock.txt`` into ``{norm_name: {'version': str, 'hashes': list[str]}}``."""
    entries, _ = _parse_lockfile_with_errors(lock_path)
    return entries


def validate_runtime_and_lockfile(
    *,
    python_version_path: Optional[Path] = None,
    runtime_path: Optional[Path] = None,
    requirements_path: Optional[Path] = None,
    lockfile_path: Optional[Path] = None,
) -> Tuple[bool, List[str]]:
    """
    Verify runtime version pins match and ``requirements-lock.txt`` covers every
    package in ``requirements.txt`` with exact ``==`` pins and SHA-256 hashes.
    """
    py_ver_file = python_version_path or (REPO_ROOT / ".python-version")
    rt_file = runtime_path or (REPO_ROOT / "runtime.txt")
    req_file = requirements_path or (REPO_ROOT / "requirements.txt")
    lock_file = lockfile_path or (REPO_ROOT / "requirements-lock.txt")

    errors: List[str] = []

    if not py_ver_file.is_file():
        errors.append(f"Missing runtime version file: {py_ver_file}")
    if not rt_file.is_file():
        errors.append(f"Missing runtime.txt file: {rt_file}")
    if py_ver_file.is_file() and rt_file.is_file():
        py_ver = py_ver_file.read_text(encoding="utf-8").strip()
        rt_ver = rt_file.read_text(encoding="utf-8").strip().removeprefix("python-")
        if py_ver != rt_ver:
            errors.append(
                f"Runtime version mismatch: .python-version='{py_ver}' vs runtime.txt='{rt_ver}'."
            )

    if not req_file.is_file():
        errors.append(f"Missing requirements file: {req_file}")
    if not lock_file.is_file():
        errors.append(f"Missing lockfile: {lock_file}")

    if req_file.is_file() and lock_file.is_file():
        required_pkgs = parse_requirements(req_file)
        locked, lock_parse_errors = _parse_lockfile_with_errors(lock_file)
        errors.extend(lock_parse_errors)

        for pkg in required_pkgs:
            key = _norm_pkg(pkg)
            if key not in locked:
                errors.append(
                    f"Lockfile out of date: '{pkg}' from requirements.txt is missing from requirements-lock.txt."
                )
            elif not locked[key]["hashes"]:
                errors.append(
                    f"Lockfile entry for '{pkg}' is missing --hash=sha256:... verification hashes."
                )

    return len(errors) == 0, errors


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate runtime version pin and hashed lockfile.")
    parser.add_argument("--python-version", default=str(REPO_ROOT / ".python-version"))
    parser.add_argument("--runtime", default=str(REPO_ROOT / "runtime.txt"))
    parser.add_argument("--requirements", default=str(REPO_ROOT / "requirements.txt"))
    parser.add_argument("--lockfile", default=str(REPO_ROOT / "requirements-lock.txt"))
    args = parser.parse_args(argv)

    ok, errors = validate_runtime_and_lockfile(
        python_version_path=Path(args.python_version),
        runtime_path=Path(args.runtime),
        requirements_path=Path(args.requirements),
        lockfile_path=Path(args.lockfile),
    )
    if not ok:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("Runtime pin and requirements-lock.txt are valid and up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
