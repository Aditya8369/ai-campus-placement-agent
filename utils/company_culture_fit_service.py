"""
Company Culture Fit Questionnaire & Ranking Service (#2387)
===========================================================
Evaluates a student's priorities across four workplace dimensions —
work hours, technical learning, remote/hybrid flexibility, and stability —
and deterministically ranks curated companies with transparent explanations,
culture notes, cited sources, and last-reviewed dates.

Guarantees:
1. Works completely offline without any AI or external API call.
2. Every ranked company includes visible priority-fit reasons and watchouts,
   plus `source` and `last_reviewed`.
3. Students can retake the questionnaire or adjust dimension weights at any time.
"""

from __future__ import annotations

import copy
import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE_PATH = PROJECT_ROOT / "data" / "company_culture_profiles.json"

DIMENSION_KEYS: Tuple[str, ...] = ("work_hours", "learning", "remote", "stability")

DEFAULT_ANSWERS: Dict[str, int] = {
    "work_hours": 4,
    "learning": 4,
    "remote": 3,
    "stability": 4,
}

DEFAULT_WEIGHTS: Dict[str, float] = {
    "work_hours": 3.0,
    "learning": 3.0,
    "remote": 3.0,
    "stability": 3.0,
}


class CompanyCultureFitError(Exception):
    """Raised when culture dataset or questionnaire inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_company_culture_data(
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load and validate curated company culture profiles and questionnaire definitions."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.is_file():
        raise CompanyCultureFitError(
            f"Company culture data file not found: {target}",
            status_code=500,
        )

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CompanyCultureFitError(
            f"Failed to parse company culture data file: {exc}",
            status_code=500,
        ) from exc

    dataset_reviewed = str(raw.get("last_reviewed") or "").strip()
    try:
        date.fromisoformat(dataset_reviewed)
    except ValueError as exc:
        raise CompanyCultureFitError(
            f"Invalid dataset last_reviewed ISO date: {dataset_reviewed!r}",
            status_code=500,
        ) from exc

    dimensions = raw.get("dimensions") or []
    dim_ids = {str(d.get("id") or "") for d in dimensions}
    if not set(DIMENSION_KEYS).issubset(dim_ids):
        raise CompanyCultureFitError(
            "Culture dataset must define work_hours, learning, remote, and stability dimensions.",
            status_code=500,
        )

    companies = raw.get("companies") or []
    if len(companies) < 3:
        raise CompanyCultureFitError(
            "Culture dataset must include at least 3 companies.",
            status_code=500,
        )

    for comp in companies:
        name = comp.get("name") or comp.get("id") or "<unknown>"
        if not str(comp.get("source") or "").strip():
            raise CompanyCultureFitError(
                f"Company {name!r} missing required culture note source.",
                status_code=500,
            )
        comp_reviewed = str(comp.get("last_reviewed") or "").strip()
        try:
            date.fromisoformat(comp_reviewed)
        except ValueError as exc:
            raise CompanyCultureFitError(
                f"Company {name!r} has invalid last_reviewed date: {comp_reviewed!r}",
                status_code=500,
            ) from exc

    return copy.deepcopy(raw)


def normalize_answers(raw_answers: Optional[Dict[str, Any]]) -> Dict[str, int]:
    """Validates and normalizes student preference answers (1-5 integer scale)."""
    source = raw_answers if isinstance(raw_answers, dict) else {}
    normalized: Dict[str, int] = {}
    for key in DIMENSION_KEYS:
        val = source.get(key, DEFAULT_ANSWERS[key])
        try:
            num = int(round(float(val)))
        except (TypeError, ValueError) as exc:
            raise CompanyCultureFitError(
                f"Answer for '{key}' must be an integer between 1 and 5."
            ) from exc
        if num < 1 or num > 5:
            raise CompanyCultureFitError(
                f"Answer for '{key}' must be between 1 and 5 (received {num})."
            )
        normalized[key] = num
    return normalized


def normalize_weights(raw_weights: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """Validates and normalizes dimension priority weights (0-5 scale)."""
    source = raw_weights if isinstance(raw_weights, dict) else {}
    normalized: Dict[str, float] = {}
    for key in DIMENSION_KEYS:
        val = source.get(key, DEFAULT_WEIGHTS[key])
        try:
            w = float(val)
        except (TypeError, ValueError) as exc:
            raise CompanyCultureFitError(
                f"Weight for '{key}' must be a number between 0 and 5."
            ) from exc
        if w < 0.0 or w > 5.0:
            raise CompanyCultureFitError(
                f"Weight for '{key}' must be between 0 and 5 (received {w})."
            )
        normalized[key] = round(w, 2)
    return normalized


def get_default_questionnaire_state() -> Dict[str, Any]:
    """Returns clean default answers and weights for initial load or retake."""
    return {
        "answers": dict(DEFAULT_ANSWERS),
        "weights": dict(DEFAULT_WEIGHTS),
        "category": "all",
    }


def evaluate_culture_fit(
    answers: Optional[Dict[str, Any]] = None,
    weights: Optional[Dict[str, Any]] = None,
    *,
    category: str = "all",
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deterministically ranks companies by weighted distance across work hours,
    learning, remote flexibility, and stability, generating visible explanations
    for every match and mismatch. Performs zero AI calls.
    """
    dataset = data or load_company_culture_data()
    clean_answers = normalize_answers(answers)
    clean_weights = normalize_weights(weights)

    weight_sum = sum(clean_weights.values())
    if weight_sum <= 0.0:
        effective_weights = {k: 1.0 for k in DIMENSION_KEYS}
        effective_sum = float(len(DIMENSION_KEYS))
    else:
        effective_weights = clean_weights
        effective_sum = weight_sum

    dim_labels = {
        str(d["id"]): str(d.get("short_label") or d.get("label") or d["id"])
        for d in (dataset.get("dimensions") or [])
    }

    clean_category = str(category or "all").strip()
    all_companies = list(dataset.get("companies") or [])
    available_categories = sorted({str(c.get("category") or "Other") for c in all_companies})

    filtered_companies = [
        c
        for c in all_companies
        if clean_category.lower() == "all"
        or str(c.get("category") or "").strip().lower() == clean_category.lower()
    ]

    ranked: List[Dict[str, Any]] = []
    for comp in filtered_companies:
        comp_dims = comp.get("dimensions") or {}
        weighted_total = 0.0
        breakdown: Dict[str, Dict[str, Any]] = {}
        matched_reasons: List[str] = []
        mismatch_notes: List[str] = []

        for key in DIMENSION_KEYS:
            student_pref = clean_answers[key]
            company_val = float(comp_dims.get(key, 3))
            dim_weight = effective_weights[key]
            norm_weight = dim_weight / effective_sum

            # Exact alignment = 1.0; max distance (4 steps) = 0.0
            diff = abs(float(student_pref) - company_val)
            closeness = max(0.0, 1.0 - (diff / 4.0))
            dim_pct = round(closeness * 100.0, 1)
            weighted_total += closeness * norm_weight

            label = dim_labels.get(key, key.replace("_", " ").title())
            if diff <= 0.5:
                status = "strong"
                matched_reasons.append(
                    f"Strong fit on {label} ({company_val:g}/5 vs your target {student_pref}/5; weight {clean_weights[key]:g}/5)."
                )
            elif diff <= 1.2:
                status = "moderate"
                matched_reasons.append(
                    f"Good alignment on {label} ({company_val:g}/5 vs your target {student_pref}/5)."
                )
            else:
                status = "mismatch"
                direction = "lower" if company_val < student_pref else "higher"
                mismatch_notes.append(
                    f"Tradeoff on {label}: {comp['name']} scores {company_val:g}/5 ({direction} than your {student_pref}/5 target; weight {clean_weights[key]:g}/5)."
                )

            breakdown[key] = {
                "label": label,
                "student_target": student_pref,
                "company_score": company_val,
                "weight": clean_weights[key],
                "match_pct": dim_pct,
                "status": status,
            }

        fit_score_pct = round(weighted_total * 100.0, 1)
        if fit_score_pct >= 80.0:
            fit_tier = "Strong Match"
        elif fit_score_pct >= 62.0:
            fit_tier = "Balanced Fit"
        else:
            fit_tier = "Tradeoff Watch"

        # Build concise explanation highlighting top-weighted aligned and mismatched priorities
        ordered_by_weight = sorted(
            DIMENSION_KEYS,
            key=lambda k: (-effective_weights[k], -breakdown[k]["match_pct"]),
        )
        top_dim = ordered_by_weight[0]
        top_label = breakdown[top_dim]["label"]
        top_match = breakdown[top_dim]["match_pct"]

        summary_parts = [
            f"Top weighted priority '{top_label}' ({clean_weights[top_dim]:g}/5) matches at {top_match}%."
        ]
        if matched_reasons:
            summary_parts.append(matched_reasons[0])
        if mismatch_notes:
            summary_parts.append(mismatch_notes[0])

        ranked.append(
            {
                "id": comp["id"],
                "name": comp["name"],
                "category": comp.get("category", "General"),
                "fit_score_pct": fit_score_pct,
                "fit_tier": fit_tier,
                "breakdown": breakdown,
                "matched_reasons": matched_reasons,
                "mismatch_notes": mismatch_notes,
                "explanation_summary": " ".join(summary_parts),
                "culture_notes": comp.get("culture_notes", ""),
                "watchouts": comp.get("watchouts", ""),
                "source": comp["source"],
                "source_url": comp.get("source_url", ""),
                "last_reviewed": comp["last_reviewed"],
                "_top_weight_match": top_match,
            }
        )

    ranked.sort(
        key=lambda item: (
            -item["fit_score_pct"],
            -item["_top_weight_match"],
            item["name"].lower(),
        )
    )
    for idx, item in enumerate(ranked, start=1):
        item.pop("_top_weight_match", None)
        item["rank"] = idx

    return {
        "deterministic": True,
        "ai_used": False,
        "dataset_last_reviewed": dataset["last_reviewed"],
        "methodology_note": dataset.get("methodology_note", ""),
        "answers": clean_answers,
        "weights": clean_weights,
        "category": clean_category,
        "available_categories": available_categories,
        "total_companies": len(ranked),
        "ranked_companies": ranked,
    }
