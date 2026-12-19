"""
Lazy Module & Attribute Loader (utils/lazy_loader.py)
======================================================
Defers importing heavy document/language libraries (PyPDF2, python-docx,
reportlab, etc.) until the feature that needs them is first invoked, and
caches the loaded objects for reuse across subsequent calls.
"""

from functools import lru_cache
import importlib
from typing import Any, Optional


@lru_cache(maxsize=None)
def lazy_import(module_path: str, attr_name: Optional[str] = None) -> Any:
    """Import ``module_path`` (and optionally ``attr_name``) once and cache it."""
    module = importlib.import_module(module_path)
    if attr_name:
        if hasattr(module, attr_name):
            return getattr(module, attr_name)
        return importlib.import_module(f"{module_path}.{attr_name}")
    return module
