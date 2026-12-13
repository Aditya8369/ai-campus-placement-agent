"""Loader and startup validator for configurable ATS scoring profiles."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


DEFAULT_SCORING_CONFIG_PATH = Path(__file__).resolve().parent.parent / "data" / "scoring_profiles.json"
REQUIRED_WEIGHT_KEYS: Tuple[str, ...] = (
    "contact_info",
    "summary",
    "skills",
    "experience",
    "projects",
    "education",
)


class ScoringConfigError(ValueError):
    """Raised when the scoring profiles configuration file is missing or invalid."""


def load_and_validate_scoring_config(
    config_path: Optional[Path] = None,
    *,
    raise_on_error: bool = True,
) -> Dict[str, Any]:
    """
    Load and validate ``data/scoring_profiles.json`` (or ``config_path``).

    Validates:
    - File exists and contains valid JSON object
    - ``default_profile`` exists in ``profiles``
    - Every profile's ``weights`` contains all 6 section keys, positive numbers,
      and sums to exactly 100
    - ``rating_thresholds`` satisfy ``0 < fair < good < excellent <= 100``
    - ``length_thresholds`` satisfy ``0 < brief_min <= optimal_min <= optimal_max <= extended_max``
    - ``required_sections`` is a non-empty list of valid section keys
    """
    path = Path(config_path) if config_path else DEFAULT_SCORING_CONFIG_PATH
    errors = []

    if not path.is_file():
        errors.append(f"Scoring config file not found: {path}")
        if raise_on_error:
            raise ScoringConfigError(errors[0])
        return {"valid": False, "errors": errors, "profiles": {}}

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON in scoring config '{path}': {exc}"
        if raise_on_error:
            raise ScoringConfigError(msg) from exc
        return {"valid": False, "errors": [msg], "profiles": {}}

    if not isinstance(raw, dict):
        msg = "Scoring config root must be a JSON object."
        if raise_on_error:
            raise ScoringConfigError(msg)
        return {"valid": False, "errors": [msg], "profiles": {}}

    profiles = raw.get("profiles")
    default_profile = raw.get("default_profile")
    if not isinstance(profiles, dict) or not profiles:
        errors.append("Scoring config must define a non-empty 'profiles' object.")
    elif not default_profile or default_profile not in profiles:
        errors.append(f"default_profile '{default_profile}' is missing from 'profiles'.")

    if isinstance(profiles, dict):
        for p_name, p_data in profiles.items():
            if not isinstance(p_data, dict):
                errors.append(f"Profile '{p_name}' must be an object.")
                continue

            weights = p_data.get("weights")
            if not isinstance(weights, dict):
                errors.append(f"Profile '{p_name}' must define a 'weights' object.")
            else:
                missing_keys = [k for k in REQUIRED_WEIGHT_KEYS if k not in weights]
                if missing_keys:
                    errors.append(
                        f"Profile '{p_name}' weights missing section(s): {', '.join(missing_keys)}."
                    )
                else:
                    total = 0
                    bad_val = False
                    for k in REQUIRED_WEIGHT_KEYS:
                        val = weights[k]
                        if not isinstance(val, (int, float)) or isinstance(val, bool) or val <= 0:
                            errors.append(
                                f"Profile '{p_name}' weight '{k}' must be a positive number (got {val!r})."
                            )
                            bad_val = True
                        else:
                            total += val
                    if not bad_val and round(total, 6) != 100:
                        errors.append(
                            f"Profile '{p_name}' weights must add up to 100 (got {total})."
                        )

            ratings = p_data.get("rating_thresholds") or {}
            try:
                exc_t = float(ratings["excellent"])
                good_t = float(ratings["good"])
                fair_t = float(ratings["fair"])
                if not (0 < fair_t < good_t < exc_t <= 100):
                    errors.append(
                        f"Profile '{p_name}' rating_thresholds must satisfy 0 < fair < good < excellent <= 100."
                    )
            except (KeyError, TypeError, ValueError):
                errors.append(
                    f"Profile '{p_name}' rating_thresholds must define numeric 'excellent', 'good', and 'fair'."
                )

            lengths = p_data.get("length_thresholds") or {}
            try:
                b_min = int(lengths["brief_min"])
                o_min = int(lengths["optimal_min"])
                o_max = int(lengths["optimal_max"])
                e_max = int(lengths["extended_max"])
                if not (0 < b_min <= o_min <= o_max <= e_max):
                    errors.append(
                        f"Profile '{p_name}' length_thresholds must satisfy 0 < brief_min <= optimal_min <= optimal_max <= extended_max."
                    )
            except (KeyError, TypeError, ValueError):
                errors.append(
                    f"Profile '{p_name}' length_thresholds must define integer 'brief_min', 'optimal_min', 'optimal_max', 'extended_max'."
                )

            req_secs = p_data.get("required_sections")
            if not isinstance(req_secs, list) or not req_secs:
                errors.append(f"Profile '{p_name}' must define a non-empty 'required_sections' list.")
            else:
                unknown = [s for s in req_secs if s not in REQUIRED_WEIGHT_KEYS]
                if unknown:
                    errors.append(
                        f"Profile '{p_name}' required_sections contains unknown key(s): {', '.join(map(str, unknown))}."
                    )

    if errors and raise_on_error:
        raise ScoringConfigError("Invalid scoring configuration:\n- " + "\n- ".join(errors))

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "default_profile": default_profile,
        "profiles": profiles or {},
    }


def get_scoring_profile(
    profile_name: Optional[str] = None,
    *,
    config_path: Optional[Path] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Return ``(resolved_profile_name, profile_dict)`` from validated config."""
    cfg = load_and_validate_scoring_config(config_path=config_path, raise_on_error=True)
    requested = (profile_name or os.getenv("ATS_SCORING_PROFILE") or cfg["default_profile"]).strip()
    profiles = cfg["profiles"]
    if requested not in profiles:
        raise ScoringConfigError(
            f"Unknown scoring profile '{requested}'. Available profiles: {', '.join(sorted(profiles.keys()))}."
        )
    return requested, profiles[requested]
