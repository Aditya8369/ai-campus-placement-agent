"""
Analysis Generation Provenance Helper (#1999).

Ensures analysis generation timestamp (`generated_at`) and model name (`model_name`)
are stored explicitly when results are generated, and strictly resolves missing
provenance on legacy records to `"Unknown"` without computing fake values at
view or export time.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

UNKNOWN_VALUE = "Unknown"


def utc_timestamp_now() -> str:
    """Return a normalized UTC timestamp string recorded when an analysis is generated."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def stamp_result_provenance(
    result_payload: Dict[str, Any],
    *,
    model_name: Optional[str] = None,
    generated_at: Optional[str] = None,
    fallback_used: Optional[bool] = None,
    primary_model: Optional[str] = None,
    models_tried: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Attach generation timestamp and model identifier directly onto a newly generated
    result dictionary before persistence. Does not overwrite existing non-empty values.
    """
    if not isinstance(result_payload, dict):
        return result_payload

    clean_model = str(model_name or "").strip()
    clean_ts = str(generated_at or "").strip()

    if not result_payload.get("model_name") and clean_model:
        result_payload["model_name"] = clean_model
    if not result_payload.get("generated_at"):
        result_payload["generated_at"] = clean_ts or utc_timestamp_now()

    if fallback_used:
        result_payload["fallback_used"] = True
        if primary_model and not result_payload.get("primary_model"):
            result_payload["primary_model"] = str(primary_model).strip()
        if models_tried and not result_payload.get("models_tried"):
            result_payload["models_tried"] = list(models_tried)

    return result_payload


def extract_result_provenance(record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Read generation date and model name strictly from stored fields.
    Legacy records created before #1999 without stored values resolve to `"Unknown"`,
    never computing current clock time or active `config.GEMINI_MODEL` at view time.
    """
    if not isinstance(record, dict):
        return {
            "generated_at": UNKNOWN_VALUE,
            "model_name": UNKNOWN_VALUE,
            "is_legacy": True,
        }

    results = record.get("results")
    if not isinstance(results, dict):
        results = {}

    raw_model = (
        results.get("model_name")
        or results.get("model_identifier")
        or record.get("model_name")
        or record.get("model_identifier")
    )
    model_str = str(raw_model).strip() if raw_model is not None else ""
    if not model_str or model_str.lower() in ("none", "null", "n/a", "unknown"):
        resolved_model = UNKNOWN_VALUE
    else:
        resolved_model = model_str

    raw_date = (
        results.get("generated_at")
        or record.get("generated_at")
        or record.get("created_at")
    )
    date_str = str(raw_date).strip() if raw_date is not None else ""
    if not date_str or date_str.lower() in ("none", "null", "n/a", "unknown"):
        resolved_date = UNKNOWN_VALUE
    else:
        resolved_date = date_str

    return {
        "generated_at": resolved_date,
        "model_name": resolved_model,
        "fallback_used": bool(results.get("fallback_used") or record.get("fallback_used")),
        "primary_model": str(results.get("primary_model") or record.get("primary_model") or "").strip(),
        "is_legacy": (resolved_model == UNKNOWN_VALUE or resolved_date == UNKNOWN_VALUE),
    }
