"""Registry and automatic module discovery for analyzers."""

from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil
from typing import Dict, List, Optional, Type, Union

from analyzers.base import BaseAnalyzer

logger = logging.getLogger(__name__)


class AnalyzerRegistry:
    """Stores and discovers ``BaseAnalyzer`` implementations by unique name."""

    def __init__(self) -> None:
        self._analyzers: Dict[str, BaseAnalyzer] = {}

    def register(
        self,
        analyzer: Union[BaseAnalyzer, Type[BaseAnalyzer]],
        *,
        replace: bool = False,
    ) -> BaseAnalyzer:
        """Register an analyzer instance or concrete ``BaseAnalyzer`` subclass."""
        instance = analyzer() if inspect.isclass(analyzer) else analyzer
        if not isinstance(instance, BaseAnalyzer):
            raise TypeError(f"Expected BaseAnalyzer instance or subclass, got {type(analyzer)!r}")

        name = (instance.name or "").strip()
        if not name:
            raise ValueError(f"Analyzer {type(instance).__name__} must define a non-empty 'name'.")

        if name in self._analyzers and not replace:
            return self._analyzers[name]

        self._analyzers[name] = instance
        return instance

    def get(self, name: str) -> BaseAnalyzer:
        """Return a registered analyzer by name or raise ``KeyError``."""
        if name not in self._analyzers:
            raise KeyError(f"Analyzer '{name}' is not registered.")
        return self._analyzers[name]

    def has(self, name: str) -> bool:
        """Return True if an analyzer with ``name`` is registered."""
        return name in self._analyzers

    def list_names(self) -> List[str]:
        """Return all registered analyzer names in registration order."""
        return list(self._analyzers.keys())

    def all(self) -> List[BaseAnalyzer]:
        """Return all registered analyzer instances."""
        return list(self._analyzers.values())

    def discover(self, package_name: str = "analyzers") -> List[str]:
        """
        Import submodules under ``package_name`` and register concrete ``BaseAnalyzer`` classes.

        Returns the list of analyzer names registered during discovery.
        """
        discovered: List[str] = []
        package = importlib.import_module(package_name)
        package_path = getattr(package, "__path__", None)
        if not package_path:
            return discovered

        for module_info in pkgutil.iter_modules(package_path):
            full_name = f"{package_name}.{module_info.name}"
            try:
                module = importlib.import_module(full_name)
            except Exception as exc:
                logger.warning(f"AnalyzerRegistry: Failed importing '{full_name}': {exc}")
                continue

            for _, obj in inspect.getmembers(module, inspect.isclass):
                if (
                    issubclass(obj, BaseAnalyzer)
                    and obj is not BaseAnalyzer
                    and not inspect.isabstract(obj)
                    and getattr(obj, "auto_register", True)
                    and getattr(obj, "name", "")
                ):
                    instance = self.register(obj)
                    if instance.name not in discovered:
                        discovered.append(instance.name)

        return discovered


default_registry = AnalyzerRegistry()


def register_analyzer(
    cls: Optional[Type[BaseAnalyzer]] = None,
    *,
    registry: Optional[AnalyzerRegistry] = None,
):
    """Class decorator to register a ``BaseAnalyzer`` subclass."""
    target_registry = registry or default_registry

    def _decorator(analyzer_cls: Type[BaseAnalyzer]) -> Type[BaseAnalyzer]:
        target_registry.register(analyzer_cls)
        return analyzer_cls

    if cls is not None:
        return _decorator(cls)
    return _decorator
