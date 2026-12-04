"""
Docstring Coverage Check & Threshold Enforcement Script (#1147)
==============================================================
Reads `[tool.interrogate]` from `pyproject.toml` and measures docstring
coverage across the main Python packages (`agents`, `blueprints`, `db`,
`routes`, `utils`), exiting with status 1 if coverage drops below `fail-under`.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PACKAGES = ("agents", "blueprints", "db", "routes", "utils")


def load_interrogate_config(pyproject_path: Optional[Path] = None) -> Dict[str, object]:
    """Loads `[tool.interrogate]` settings from `pyproject.toml`."""
    target = Path(pyproject_path or (PROJECT_ROOT / "pyproject.toml"))
    text = target.read_text(encoding="utf-8")

    try:
        import tomllib  # Python 3.11+

        parsed = tomllib.loads(text)
        section = parsed.get("tool", {}).get("interrogate", {})
        if isinstance(section, dict) and section:
            return section
    except ImportError:
        pass

    # Fallback parser for Python 3.9/3.10 without tomli installed
    in_section = False
    cfg: Dict[str, object] = {}
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            in_section = line == "[tool.interrogate]"
            continue
        if not in_section or "=" not in line:
            continue
        k, v = (part.strip() for part in line.split("=", 1))
        if v.lower() in ("true", "false"):
            cfg[k] = v.lower() == "true"
        elif re.fullmatch(r"\d+(?:\.\d+)?", v):
            cfg[k] = float(v)
    return cfg


def count_file_docstrings(
    py_path: Path,
    *,
    ignore_init_method: bool = True,
    ignore_init_module: bool = True,
    ignore_magic: bool = True,
    ignore_nested_functions: bool = True,
) -> Tuple[int, int]:
    """Returns `(documented_items, total_items)` for a Python source file."""
    source = py_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_path))

    total = 0
    covered = 0

    if not (ignore_init_module and py_path.name == "__init__.py"):
        total += 1
        if ast.get_docstring(tree) is not None:
            covered += 1

    def _visit_body(body: Iterable[ast.stmt], inside_func: bool = False) -> None:
        nonlocal total, covered
        for node in body:
            if isinstance(node, ast.ClassDef):
                total += 1
                if ast.get_docstring(node) is not None:
                    covered += 1
                _visit_body(node.body, inside_func=False)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if inside_func and ignore_nested_functions:
                    continue
                name = node.name
                is_magic = name.startswith("__") and name.endswith("__")
                if (name == "__init__" and ignore_init_method) or (is_magic and ignore_magic):
                    _visit_body(node.body, inside_func=True)
                    continue
                total += 1
                if ast.get_docstring(node) is not None:
                    covered += 1
                _visit_body(node.body, inside_func=True)

    _visit_body(tree.body, inside_func=False)
    return covered, total


def measure_docstring_coverage(
    package_dirs: Iterable[Path],
    *,
    ignore_init_method: bool = True,
    ignore_init_module: bool = True,
    ignore_magic: bool = True,
    ignore_nested_functions: bool = True,
) -> Dict[str, object]:
    """Computes per-package and overall docstring coverage across target directories."""
    per_package: List[Dict[str, object]] = []
    grand_covered = 0
    grand_total = 0

    for pkg_dir in package_dirs:
        p_path = Path(pkg_dir)
        pkg_cov = 0
        pkg_tot = 0
        for py in sorted(p_path.rglob("*.py")):
            c, t = count_file_docstrings(
                py,
                ignore_init_method=ignore_init_method,
                ignore_init_module=ignore_init_module,
                ignore_magic=ignore_magic,
                ignore_nested_functions=ignore_nested_functions,
            )
            pkg_cov += c
            pkg_tot += t

        pkg_pct = round((pkg_cov / pkg_tot * 100.0), 2) if pkg_tot else 100.0
        per_package.append({
            "package": p_path.name,
            "covered": pkg_cov,
            "total": pkg_tot,
            "percentage": pkg_pct,
        })
        grand_covered += pkg_cov
        grand_total += pkg_tot

    overall_pct = round((grand_covered / grand_total * 100.0), 2) if grand_total else 100.0
    return {
        "covered": grand_covered,
        "total": grand_total,
        "percentage": overall_pct,
        "packages": per_package,
    }


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint enforcing `[tool.interrogate].fail-under`."""
    parser = argparse.ArgumentParser(description="Check docstring coverage against pyproject.toml threshold.")
    parser.add_argument("paths", nargs="*", default=list(DEFAULT_PACKAGES), help="Package directories to inspect.")
    parser.add_argument("--fail-under", type=float, default=None, help="Minimum required docstring coverage (percent).")
    parser.add_argument("--pyproject", default=str(PROJECT_ROOT / "pyproject.toml"), help="Path to pyproject.toml.")
    args = parser.parse_args(argv)

    cfg = load_interrogate_config(Path(args.pyproject))
    threshold = float(args.fail_under if args.fail_under is not None else cfg.get("fail-under", 85.0))

    target_dirs = [Path(p) if Path(p).is_absolute() else (PROJECT_ROOT / p) for p in args.paths]
    report = measure_docstring_coverage(
        target_dirs,
        ignore_init_method=bool(cfg.get("ignore-init-method", True)),
        ignore_init_module=bool(cfg.get("ignore-init-module", True)),
        ignore_magic=bool(cfg.get("ignore-magic", True)),
        ignore_nested_functions=bool(cfg.get("ignore-nested-functions", True)),
    )

    for pkg in report["packages"]:
        print(f"  {pkg['package']:12s}: {pkg['covered']:4d}/{pkg['total']:4d} ({pkg['percentage']:.2f}%)")
    print(f"Docstring coverage: {report['covered']}/{report['total']} ({report['percentage']:.2f}%) | Threshold: {threshold:.2f}%")

    if report["percentage"] < threshold:
        print(f"FAILED: Docstring coverage {report['percentage']:.2f}% is below threshold {threshold:.2f}%.")
        return 1

    print("PASSED: Docstring coverage meets configured threshold.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
