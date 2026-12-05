"""Validator ensuring runtime pin and hashed lockfile stay in sync with requirements.txt."""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys
from typing import Dict, List, Optional, Tuple


REPO_ROOT = Path(__file__).resolve().parent.parent
_REQ_NAME_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)")
_LOCK_ENTRY_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)==([^\s\\]+)")
_HASH_RE = re.compile(r"--hash=sha256:[0-9a-fA-F]{64}")


def _norm_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(req_path: Path) -> List[str]:
    names: List[str] = []
    for raw_line in req_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = _REQ_NAME_RE.match(line)
        if m:
            names.append(m.group(1))
    return names


def parse_lockfile(lock_path: Path) -> Dict[str, Dict[str, object]]:
    """Parse ``requirements-lock.txt`` into ``{norm_name: {'version': str, 'hashes': list[str]}}``."""
    entries: Dict[str, Dict[str, object]] = {}
    current_key: Optional[str] = None

    for raw_line in lock_path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = _LOCK_ENTRY_RE.match(stripped)
        if m:
            current_key = _norm_pkg(m.group(1))
            entries[current_key] = {
                "name": m.group(1),
                "version": m.group(2),
                "hashes": _HASH_RE.findall(stripped),
            }
        elif current_key is not None:
            hashes = _HASH_RE.findall(stripped)
            if hashes:
                entries[current_key]["hashes"].extend(hashes)  # type: ignore[union-attr]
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
        locked = parse_lockfile(lock_file)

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
