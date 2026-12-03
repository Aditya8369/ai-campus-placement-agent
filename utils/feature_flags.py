"""Centralized environment-driven feature flags with documented defaults."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple

logger = logging.getLogger(__name__)

_TRUTHY = frozenset({"1", "true", "yes", "on"})
_FALSY = frozenset({"0", "false", "no", "off"})


@dataclass(frozen=True)
class FeatureFlagDefinition:
    """Metadata and routing rules for a single deployment feature flag."""

    name: str
    env_var: str
    default: bool
    description: str
    route_prefixes: Tuple[str, ...] = ()


FEATURE_FLAG_DEFINITIONS: Dict[str, FeatureFlagDefinition] = {
    "ai_features": FeatureFlagDefinition(
        name="ai_features",
        env_var="FEATURE_AI_FEATURES",
        default=True,
        description="Enable AI-powered resume analysis, cover letters, roadmaps, and bullet rewrites.",
        route_prefixes=(
            "/analyze",
            "/api/analysis/start",
            "/api/analysis/rerun",
            "/cover-letter",
            "/api/cover-letter",
            "/api/roadmap",
            "/api/bullet-rewrites",
        ),
    ),
    "demo_mode": FeatureFlagDefinition(
        name="demo_mode",
        env_var="FEATURE_DEMO_MODE",
        default=True,
        description="Enable one-click sample resume demo mode.",
        route_prefixes=("/demo",),
    ),
    "github_analyzer": FeatureFlagDefinition(
        name="github_analyzer",
        env_var="FEATURE_GITHUB_ANALYZER",
        default=True,
        description="Enable GitHub profile analyzer and resume GitHub evidence integration.",
        route_prefixes=("/github-analyzer", "/api/github", "/api/resume/github-evidence"),
    ),
    "linkedin_analyzer": FeatureFlagDefinition(
        name="linkedin_analyzer",
        env_var="FEATURE_LINKEDIN_ANALYZER",
        default=True,
        description="Enable LinkedIn profile analyzer and suggestions.",
        route_prefixes=("/linkedin-analyzer", "/api/linkedin"),
    ),
    "coding_practice": FeatureFlagDefinition(
        name="coding_practice",
        env_var="FEATURE_CODING_PRACTICE",
        default=True,
        description="Enable DSA coding practice workspace and submissions.",
        route_prefixes=("/coding-practice", "/api/coding"),
    ),
    "mock_interview": FeatureFlagDefinition(
        name="mock_interview",
        env_var="FEATURE_MOCK_INTERVIEW",
        default=True,
        description="Enable AI mock interview sessions and interview history.",
        route_prefixes=("/interview", "/api/interview"),
    ),
    "gd_practice": FeatureFlagDefinition(
        name="gd_practice",
        env_var="FEATURE_GD_PRACTICE",
        default=True,
        description="Enable Group Discussion (GD) practice simulator.",
        route_prefixes=("/group-discussion", "/api/gd"),
    ),
    "aptitude": FeatureFlagDefinition(
        name="aptitude",
        env_var="FEATURE_APTITUDE",
        default=True,
        description="Enable aptitude practice tests and scoring.",
        route_prefixes=("/aptitude", "/api/aptitude"),
    ),
    "job_tracker": FeatureFlagDefinition(
        name="job_tracker",
        env_var="FEATURE_JOB_TRACKER",
        default=True,
        description="Enable placement application tracker and internship listings.",
        route_prefixes=("/applications", "/api/applications", "/internships", "/jobs"),
    ),
    "batch_compare": FeatureFlagDefinition(
        name="batch_compare",
        env_var="FEATURE_BATCH_COMPARE",
        default=True,
        description="Enable multi-company batch resume comparison.",
        route_prefixes=("/batch-compare", "/api/batch-compare"),
    ),
}

_KNOWN_ENV_VARS = {defn.env_var: name for name, defn in FEATURE_FLAG_DEFINITIONS.items()}


def parse_flag_bool(raw_value: Optional[str], *, default: bool, flag_name: str) -> bool:
    """Parse an environment variable string into a boolean, warning on invalid values."""
    if raw_value is None:
        return default
    normalized = str(raw_value).strip().lower()
    if normalized == "":
        return default
    if normalized in _TRUTHY:
        return True
    if normalized in _FALSY:
        return False
    logger.warning(
        "Invalid boolean value '%s' for feature flag '%s'; using default %s.",
        raw_value,
        flag_name,
        default,
    )
    return default


def get_feature_flags(environ: Optional[Mapping[str, str]] = None) -> Dict[str, bool]:
    """
    Resolve all documented feature flags from environment variables.

    Unknown ``FEATURE_*`` environment variables or unknown entries in
    ``FEATURE_FLAGS`` are ignored with a warning.
    """
    env = os.environ if environ is None else environ
    resolved: Dict[str, bool] = {
        name: defn.default for name, defn in FEATURE_FLAG_DEFINITIONS.items()
    }

    # Warn on unknown FEATURE_* environment variables
    for key in env:
        if key.startswith("FEATURE_") and key != "FEATURE_FLAGS" and key not in _KNOWN_ENV_VARS:
            logger.warning("Ignoring unknown feature flag environment variable '%s'.", key)

    # Apply documented FEATURE_<NAME> variables
    for name, defn in FEATURE_FLAG_DEFINITIONS.items():
        if defn.env_var in env:
            resolved[name] = parse_flag_bool(
                env.get(defn.env_var),
                default=defn.default,
                flag_name=name,
            )

    # Optional comma-separated overrides: FEATURE_FLAGS="ai_features=false,demo_mode=true"
    raw_overrides = env.get("FEATURE_FLAGS")
    if raw_overrides:
        for entry in str(raw_overrides).split(","):
            entry = entry.strip()
            if not entry:
                continue
            if "=" not in entry:
                logger.warning("Ignoring malformed FEATURE_FLAGS entry '%s'.", entry)
                continue
            raw_name, raw_val = entry.split("=", 1)
            flag_name = raw_name.strip().lower()
            if flag_name not in FEATURE_FLAG_DEFINITIONS:
                logger.warning("Ignoring unknown feature flag '%s' in FEATURE_FLAGS.", flag_name)
                continue
            defn = FEATURE_FLAG_DEFINITIONS[flag_name]
            resolved[flag_name] = parse_flag_bool(
                raw_val,
                default=resolved[flag_name],
                flag_name=flag_name,
            )

    return resolved


def is_feature_enabled(
    flag_name: str,
    environ: Optional[Mapping[str, str]] = None,
) -> bool:
    """
    Return whether ``flag_name`` is enabled.

    Unknown flag names are ignored with a warning and return ``False``.
    """
    normalized = (flag_name or "").strip().lower()
    if normalized not in FEATURE_FLAG_DEFINITIONS:
        logger.warning("Ignoring unknown feature flag '%s'.", flag_name)
        return False
    return get_feature_flags(environ).get(normalized, False)


def get_flag_for_path(path: str) -> Optional[str]:
    """Return the feature flag name guarding ``path``, or ``None`` if unguarded."""
    normalized_path = (path or "").strip()
    if not normalized_path:
        return None
    for name, defn in FEATURE_FLAG_DEFINITIONS.items():
        for prefix in defn.route_prefixes:
            if normalized_path == prefix or normalized_path.startswith(prefix + "/"):
                return name
    return None


def log_enabled_feature_flags(
    flags: Optional[Mapping[str, bool]] = None,
    logger_obj: Optional[logging.Logger] = None,
) -> List[str]:
    """
    Print and log the names of enabled feature flags at startup without secrets.

    Returns the sorted list of enabled flag names.
    """
    resolved = dict(flags) if flags is not None else get_feature_flags()
    enabled_names = sorted(name for name, enabled in resolved.items() if enabled)
    summary = ", ".join(enabled_names) if enabled_names else "(none)"
    message = f"Enabled feature flags: {summary}"
    print(message)
    (logger_obj or logger).info(message)
    return enabled_names


def get_feature_flag_docs() -> List[Dict[str, Any]]:
    """Return structured documentation metadata for all known feature flags."""
    return [
        {
            "name": defn.name,
            "env_var": defn.env_var,
            "default": defn.default,
            "description": defn.description,
            "route_prefixes": list(defn.route_prefixes),
        }
        for defn in FEATURE_FLAG_DEFINITIONS.values()
    ]
