"""Scoring-version metadata and comparison notice helpers.

Stores the scoring version used for each saved analysis and warns students
when comparing two analyses that used different scoring rules.
"""

from __future__ import annotations

from typing import Any, Dict


CURRENT_SCORING_VERSION = "v2.0"


def attach_scoring_version(
    analysis_result: Dict[str, Any],
    scoring_version: str = CURRENT_SCORING_VERSION,
) -> Dict[str, Any]:
    """Attach `scoring_version` metadata to an analysis result."""
    updated = dict(analysis_result or {})
    updated["scoring_version"] = scoring_version
    return updated


def compare_analysis_scoring_versions(
    older_analysis: Dict[str, Any],
    newer_analysis: Dict[str, Any],
) -> Dict[str, Any]:
    """Compare scoring versions of two analyses and warn if they differ."""
    v_old = str((older_analysis or {}).get("scoring_version") or "unknown")
    v_new = str((newer_analysis or {}).get("scoring_version") or "unknown")
    versions_differ = v_old != v_new

    notice = (
        f"Scoring rules changed between these analyses ({v_old} vs {v_new}). "
        "A score difference may reflect the scoring update as well as resume edits."
        if versions_differ
        else ""
    )
    return {
        "older_version": v_old,
        "newer_version": v_new,
        "versions_differ": versions_differ,
        "comparison_notice": notice,
    }
