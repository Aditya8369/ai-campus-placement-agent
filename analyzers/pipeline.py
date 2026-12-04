"""Fault-isolated pipeline for executing selected analyzers."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from analyzers.base import AnalyzerResult, validate_result_schema
from analyzers.registry import AnalyzerRegistry, default_registry

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Aggregated output from running a sequence of analyzers."""

    sections: Dict[str, Any] = field(default_factory=dict)
    section_status: Dict[str, str] = field(default_factory=dict)
    section_errors: Dict[str, str] = field(default_factory=dict)
    analyzer_results: Dict[str, AnalyzerResult] = field(default_factory=dict)


class AnalyzerPipeline:
    """
    Executes selected analyzers in sequence while isolating failures.

    If an analyzer raises an error or fails schema validation, only its own
    section records an error and ``'unavailable'`` status; remaining analyzers
    continue running normally.
    """

    def __init__(self, registry: Optional[AnalyzerRegistry] = None) -> None:
        self.registry = registry or default_registry

    def run(
        self,
        context: Dict[str, Any],
        selected: Optional[Sequence[str]] = None,
    ) -> PipelineResult:
        """
        Run ``selected`` analyzers (or all registered analyzers if ``selected`` is None).

        Each successful section is also exposed to subsequent analyzers via
        ``context["processed_results"]`` so downstream analyzers can read upstream outputs.
        """
        names: List[str] = list(selected) if selected is not None else self.registry.list_names()
        pipeline_result = PipelineResult()

        working_context = dict(context)
        processed_results = dict(working_context.get("processed_results") or {})
        working_context["processed_results"] = processed_results

        initial_status = working_context.get("section_status") or {}

        for name in names:
            try:
                analyzer = self.registry.get(name)
            except KeyError as exc:
                err_msg = str(exc)
                logger.warning(f"AnalyzerPipeline: {err_msg}")
                pipeline_result.sections[name] = {"status": "unavailable", "error": err_msg}
                pipeline_result.section_status[name] = "unavailable"
                pipeline_result.section_errors[name] = err_msg
                pipeline_result.analyzer_results[name] = AnalyzerResult(
                    name=name,
                    status="error",
                    data=pipeline_result.sections[name],
                    error=err_msg,
                )
                continue

            try:
                analyzer.validate_inputs(working_context)
                raw_output = analyzer.run(working_context)

                if isinstance(raw_output, AnalyzerResult):
                    section_data = raw_output.data
                    section_status = raw_output.status or "available"
                    section_error = raw_output.error
                else:
                    section_data = raw_output
                    section_status = initial_status.get(name, "available")
                    section_error = None

                validate_result_schema(analyzer.result_schema, section_data)

                pipeline_result.sections[name] = section_data
                pipeline_result.section_status[name] = section_status
                if section_error:
                    pipeline_result.section_errors[name] = section_error
                pipeline_result.analyzer_results[name] = AnalyzerResult(
                    name=name,
                    status=section_status,
                    data=section_data,
                    error=section_error,
                )
                processed_results[name] = section_data

            except Exception as exc:
                err_msg = str(exc) or exc.__class__.__name__
                logger.warning(f"AnalyzerPipeline: Analyzer '{name}' failed in isolation: {err_msg}")

                fallback = analyzer.default_fallback()
                if isinstance(fallback, dict):
                    fallback = dict(fallback)
                    fallback["status"] = "unavailable"
                    fallback["error"] = err_msg

                pipeline_result.sections[name] = fallback
                pipeline_result.section_status[name] = "unavailable"
                pipeline_result.section_errors[name] = err_msg
                pipeline_result.analyzer_results[name] = AnalyzerResult(
                    name=name,
                    status="error",
                    data=fallback,
                    error=err_msg,
                )
                processed_results[name] = fallback

        return pipeline_result
