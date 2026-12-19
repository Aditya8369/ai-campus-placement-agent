"""AST-based undefined-symbol guard for legacy route handlers."""

from __future__ import annotations

import ast
import builtins
from typing import List, Set


BUILTIN_NAMES: Set[str] = set(dir(builtins))


def find_undefined_names_in_source(source_code: str) -> List[str]:
    """Return sorted undefined global/local symbol names referenced in Python source."""
    tree = ast.parse(source_code or "")
    defined: Set[str] = set(BUILTIN_NAMES)
    referenced: Set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            for arg in getattr(getattr(node, "args", None), "args", []):
                defined.add(arg.arg)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                defined.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                defined.add(alias.asname or alias.name)
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Store):
                defined.add(node.id)
            elif isinstance(node.ctx, ast.Load):
                referenced.add(node.id)

    return sorted(referenced - defined)
