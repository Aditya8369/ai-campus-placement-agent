"""Base interface and result schema primitives for placement analyzers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple


class SchemaValidationError(ValueError):
    """Raised when an analyzer output does not match its declared result_schema."""


def validate_result_schema(result_schema: Optional[Dict[str, Any]], data: Any) -> None:
    """
    Validate analyzer output against a lightweight declarative result schema.

    Supported schema keys:
    - ``type``: expected Python type or tuple of types (e.g. ``dict``, ``list``)
    - ``required_keys``: iterable of keys that must exist when ``data`` is a ``dict``
    - ``nullable``: whether ``None`` is permitted (default ``False``)
    """
    if not result_schema:
        return

    if data is None:
        if result_schema.get("nullable", False):
            return
        raise SchemaValidationError("Analyzer returned None for non-nullable result_schema.")

    expected_type = result_schema.get("type")
    if expected_type is not None and not isinstance(data, expected_type):
        raise SchemaValidationError(
            f"Expected result type {expected_type}, got {type(data).__name__}."
        )

    required_keys = result_schema.get("required_keys")
    if required_keys and isinstance(data, dict):
        missing = [key for key in required_keys if key not in data]
        if missing:
            raise SchemaValidationError(
                f"Missing required keys in analyzer result: {', '.join(missing)}"
            )


@dataclass
class AnalyzerResult:
    """Standardized envelope for an individual analyzer execution."""

    name: str
    status: str = "available"
    data: Any = None
    error: Optional[str] = None
    schema_version: str = "1.0"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "data": self.data,
            "error": self.error,
            "schema_version": self.schema_version,
            "metadata": dict(self.metadata),
        }


class BaseAnalyzer(ABC):
    """
    Shared contract that all independent analyzers must implement.

    Attributes:
        name: Unique section key for the analyzer (e.g. ``"resume_analysis"``).
        required_inputs: Context keys that must be present before ``run()`` executes.
        result_schema: Declarative schema dict checked against ``run()`` output.
        auto_register: Set to ``False`` on abstract/helper classes to skip discovery.
    """

    name: str = ""
    required_inputs: Tuple[str, ...] = ()
    result_schema: Dict[str, Any] = {}
    auto_register: bool = True

    def validate_inputs(self, context: Dict[str, Any]) -> None:
        """Ensure every key in ``required_inputs`` is present in ``context``."""
        missing = [key for key in self.required_inputs if key not in context]
        if missing:
            raise ValueError(
                f"Analyzer '{self.name}' missing required input(s): {', '.join(missing)}"
            )

    def default_fallback(self) -> Any:
        """
        Return a safe fallback value when this analyzer fails.

        Defaults to an empty dict or list matching ``result_schema['type']`` if set.
        """
        expected_type = self.result_schema.get("type") if self.result_schema else dict
        if expected_type is list:
            return []
        if expected_type is dict:
            return {}
        return None

    @abstractmethod
    def run(self, context: Dict[str, Any]) -> Any:
        """Execute analysis using ``context`` and return structured section data."""
