"""Environment variable configuration audit helper (#2309).

Scans Python application modules for ``os.getenv`` and ``os.environ`` lookups
and verifies every referenced key either appears with a descriptive comment in
``.env.example`` or is documented in ``.env-audit-allowlist.json``.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

_ENV_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")
DEFAULT_SCAN_DIRS: Tuple[str, ...] = (
    "agents",
    "blueprints",
    "db",
    "routes",
    "scripts",
    "services",
    "utils",
)
DEFAULT_TOP_FILES: Tuple[str, ...] = (
    "app.py",
    "config.py",
    "gunicorn.conf.py",
    "prompts.py",
    "seed.py",
    "wsgi.py",
)


def _iter_python_files(
    repo_root: pathlib.Path,
    scan_dirs: Optional[Sequence[str]] = None,
    top_files: Optional[Sequence[str]] = None,
) -> List[pathlib.Path]:
    dirs = DEFAULT_SCAN_DIRS if scan_dirs is None else scan_dirs
    tops = DEFAULT_TOP_FILES if top_files is None else top_files
    files: List[pathlib.Path] = []
    for name in tops:
        candidate = repo_root / name
        if candidate.is_file():
            files.append(candidate)
    for rel_dir in dirs:
        base = repo_root / rel_dir
        if base.is_dir():
            files.extend(sorted(base.rglob("*.py")))
    return files


def scan_env_keys_in_source(
    source: str, rel_path: str = "<string>"
) -> Dict[str, List[Tuple[str, int]]]:
    """Extract literal env var keys read via ``os.getenv`` or ``os.environ``."""
    refs: Dict[str, List[Tuple[str, int]]] = {}

    def _record(key: str, lineno: int) -> None:
        if _ENV_KEY_RE.fullmatch(key):
            refs.setdefault(key, []).append((rel_path, lineno))

    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        for m in re.finditer(
            r"os\.(?:getenv|environ(?:\.get|\.setdefault|\.pop)?)\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]",
            source,
        ):
            _record(m.group(1), source.count("\n", 0, m.start()) + 1)
        for m in re.finditer(
            r"os\.environ\s*\[\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\]", source
        ):
            _record(m.group(1), source.count("\n", 0, m.start()) + 1)
        return refs

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            is_env_call = (
                isinstance(fn, ast.Attribute)
                and fn.attr == "getenv"
                and isinstance(fn.value, ast.Name)
                and fn.value.id == "os"
            ) or (
                isinstance(fn, ast.Attribute)
                and fn.attr in ("get", "setdefault", "pop")
                and isinstance(fn.value, ast.Attribute)
                and fn.value.attr == "environ"
                and isinstance(fn.value.value, ast.Name)
                and fn.value.value.id == "os"
            )
            if is_env_call and node.args:
                arg0 = node.args[0]
                if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                    _record(arg0.value, node.lineno)
        elif isinstance(node, ast.Subscript):
            val = node.value
            if (
                isinstance(val, ast.Attribute)
                and val.attr == "environ"
                and isinstance(val.value, ast.Name)
                and val.value.id == "os"
            ):
                sl = node.slice
                if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                    _record(sl.value, node.lineno)
        elif isinstance(node, ast.Compare):
            for op, comp in zip(node.ops, node.comparators):
                if (
                    isinstance(op, (ast.In, ast.NotIn))
                    and isinstance(comp, ast.Attribute)
                    and comp.attr == "environ"
                    and isinstance(comp.value, ast.Name)
                    and comp.value.id == "os"
                    and isinstance(node.left, ast.Constant)
                    and isinstance(node.left.value, str)
                ):
                    _record(node.left.value, node.lineno)
    return refs


def scan_repository_env_keys(
    repo_root: pathlib.Path,
    *,
    scan_dirs: Optional[Sequence[str]] = None,
    top_files: Optional[Sequence[str]] = None,
) -> Dict[str, List[Tuple[str, int]]]:
    """Scan all project Python modules for ``os.getenv`` / ``os.environ`` keys."""
    combined: Dict[str, List[Tuple[str, int]]] = {}
    for py_file in _iter_python_files(repo_root, scan_dirs=scan_dirs, top_files=top_files):
        try:
            rel = py_file.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            rel = py_file.name
        src = py_file.read_text(encoding="utf-8", errors="ignore")
        for key, locs in scan_env_keys_in_source(src, rel_path=rel).items():
            combined.setdefault(key, []).extend(locs)
    return combined


def parse_env_example(env_example_path: pathlib.Path) -> Dict[str, Dict[str, Any]]:
    """Parse `.env.example` keys and verify whether each has a preceding comment."""
    lines = env_example_path.read_text(encoding="utf-8").splitlines()
    entries: Dict[str, Dict[str, Any]] = {}
    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        if not _ENV_KEY_RE.fullmatch(key):
            continue
        has_comment = False
        for back in range(idx - 2, -1, -1):
            prev = lines[back].strip()
            if not prev:
                break
            if prev.startswith("#"):
                has_comment = True
                break
        entries[key] = {"line": idx, "has_comment": has_comment}
    return entries


def load_env_allowlist(allowlist_path: pathlib.Path) -> Dict[str, str]:
    """Load explicit allowlisted env var names and their justifications."""
    if not allowlist_path.exists():
        return {}
    raw = json.loads(allowlist_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Allowlist JSON must be a dictionary.")
    items = raw.get("allowlist") or {}
    if not isinstance(items, dict):
        raise ValueError("Allowlist 'allowlist' section must be a JSON object.")
    return {str(k).strip(): str(v).strip() for k, v in items.items() if str(k).strip()}


def audit_env_configuration(
    repo_root: pathlib.Path,
    *,
    env_example_path: Optional[pathlib.Path] = None,
    allowlist_path: Optional[pathlib.Path] = None,
    scan_dirs: Optional[Sequence[str]] = None,
    top_files: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Compare code ``os.getenv``/``os.environ`` keys against ``.env.example`` and allowlist."""
    target_env = env_example_path or (repo_root / ".env.example")
    target_allowlist = allowlist_path or (repo_root / ".env-audit-allowlist.json")

    code_refs = scan_repository_env_keys(
        repo_root,
        scan_dirs=scan_dirs,
        top_files=top_files,
    )
    env_entries = parse_env_example(target_env)
    allowlist = load_env_allowlist(target_allowlist)

    missing_keys: List[Dict[str, Any]] = []
    for key in sorted(code_refs):
        if key not in env_entries and key not in allowlist:
            missing_keys.append(
                {
                    "key": key,
                    "locations": [f"{p}:{ln}" for p, ln in code_refs[key]],
                }
            )

    uncommented_keys = sorted(
        key for key, meta in env_entries.items() if not meta["has_comment"]
    )
    blank_allowlist_reasons = sorted(
        key for key, reason in allowlist.items() if not reason
    )

    passed = (
        not missing_keys
        and not uncommented_keys
        and not blank_allowlist_reasons
    )
    return {
        "passed": passed,
        "code_keys_count": len(code_refs),
        "env_example_keys_count": len(env_entries),
        "allowlist_keys_count": len(allowlist),
        "missing_keys": missing_keys,
        "uncommented_keys": uncommented_keys,
        "blank_allowlist_reasons": blank_allowlist_reasons,
    }
