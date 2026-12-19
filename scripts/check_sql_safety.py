#!/usr/bin/env python3
"""
AST SQL Safety Linter (#2069)
=============================
Scans production Python source files and fails if any SQL statement is built with:
  - f-strings (`ast.JoinedStr`)
  - `.format(...)` calls
  - `%` string formatting

Usage:
    python3 scripts/check_sql_safety.py
"""

from __future__ import annotations

import ast
import pathlib
import re
import sys
from typing import List, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", "tests", "htmlcov", ".venv", "venv", "node_modules"}

SQL_STATEMENT_RE = re.compile(
    r"^\s*(?:"
    r"SELECT\b.+\bFROM\b|"
    r"INSERT\s+(?:OR\s+\w+\s+)?INTO\b|"
    r"UPDATE\s+\S+\s+SET\b|"
    r"DELETE\s+FROM\b|"
    r"CREATE\s+(?:TABLE|INDEX|UNIQUE)\b|"
    r"ALTER\s+TABLE\b|"
    r"DROP\s+(?:TABLE|INDEX)\b|"
    r"WITH\s+\S+\s+AS\b|"
    r"PRAGMA\s+[A-Za-z_][A-Za-z0-9_]*\s*(?:=|\(|$)|"
    r"EXPLAIN\s+QUERY\s+PLAN\b|"
    r"SAVEPOINT\b|"
    r"RELEASE\s+SAVEPOINT\b|"
    r"ROLLBACK\s+TO\s+SAVEPOINT\b"
    r")",
    re.IGNORECASE | re.DOTALL,
)


def _static_fstring_text(node: ast.JoinedStr) -> str:
    return "".join(
        val.value
        for val in node.values
        if isinstance(val, ast.Constant) and isinstance(val.value, str)
    )


def scan_source_for_unsafe_sql(
    source_code: str,
    filename: str = "<string>",
) -> List[Tuple[str, int, str, str]]:
    """
    Inspect Python ``source_code`` via AST and return violations as
    ``(filename, lineno, rule_id, snippet)``.
    """
    violations: List[Tuple[str, int, str, str]] = []
    tree = ast.parse(source_code, filename=filename)

    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            static_text = _static_fstring_text(node)
            if SQL_STATEMENT_RE.search(static_text):
                snippet = " ".join(static_text.split())[:100]
                violations.append((filename, node.lineno, "sql-fstring", snippet))

        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "format"
            and isinstance(node.func.value, ast.Constant)
            and isinstance(node.func.value.value, str)
        ):
            raw = node.func.value.value
            if SQL_STATEMENT_RE.search(raw):
                snippet = " ".join(raw.split())[:100]
                violations.append((filename, node.lineno, "sql-format", snippet))

        elif (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Mod)
            and isinstance(node.left, ast.Constant)
            and isinstance(node.left.value, str)
        ):
            raw = node.left.value
            if SQL_STATEMENT_RE.search(raw):
                snippet = " ".join(raw.split())[:100]
                violations.append((filename, node.lineno, "sql-percent-format", snippet))

    return violations


def scan_repository(root: pathlib.Path = REPO_ROOT) -> List[Tuple[str, int, str, str]]:
    """Scan all non-test Python files under ``root`` for unsafe SQL string formatting."""
    all_violations: List[Tuple[str, int, str, str]] = []
    for path in sorted(root.rglob("*.py")):
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        try:
            all_violations.extend(scan_source_for_unsafe_sql(source, str(path.relative_to(root))))
        except SyntaxError:
            continue
    return all_violations


def main() -> int:
    violations = scan_repository(REPO_ROOT)
    if violations:
        print(f"SQL safety lint failed with {len(violations)} violation(s):", file=sys.stderr)
        for fname, lineno, rule_id, snippet in violations:
            print(f"  {fname}:{lineno} [{rule_id}] {snippet}", file=sys.stderr)
        return 1
    print("SQL safety lint passed: 0 SQL f-string/format() violations found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
