"""
Job Description Input Limit & Truncation Tracking Helper (#1244)
==================================================================
Provides a single source of truth for the maximum analysed job description
length (`JOB_DESCRIPTION_MAX_CHARS = 15000`), reversible truncation modes
(`head` and `head_tail` keeping first + last sections), and explicit
truncation metadata stored on completed analyses so results pages warn
students whenever an over-limit description was trimmed.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

JOB_DESCRIPTION_MAX_CHARS: int = 15000
_HEAD_TAIL_SEPARATOR: str = "\n...\n"


def prepare_job_description(
    raw_text: Optional[str],
    *,
    max_chars: int = JOB_DESCRIPTION_MAX_CHARS,
    strategy: str = "head",
) -> Dict[str, Any]:
    """
    Validate and normalize a job description against `max_chars`.
    - Text under or equal to `max_chars` is returned unchanged with `was_truncated=False`.
    - Text over `max_chars` is trimmed using `strategy` (`"head"` or `"head_tail"`)
      and records `original_length`, `final_length`, and `ignored_chars`.
    """
    cleaned = str(raw_text or "").strip()
    original_length = len(cleaned)
    clean_strategy = str(strategy or "head").strip().lower()
    if clean_strategy not in ("head", "head_tail"):
        clean_strategy = "head"

    if original_length <= max_chars:
        return {
            "text": cleaned,
            "original_length": original_length,
            "final_length": original_length,
            "limit": max_chars,
            "was_truncated": False,
            "ignored_chars": 0,
            "strategy": "none",
        }

    ignored_chars = original_length - max_chars
    if clean_strategy == "head_tail" and max_chars > len(_HEAD_TAIL_SEPARATOR) + 10:
        usable = max_chars - len(_HEAD_TAIL_SEPARATOR)
        head_len = usable // 2
        tail_len = usable - head_len
        trimmed = f"{cleaned[:head_len].rstrip()}{_HEAD_TAIL_SEPARATOR}{cleaned[-tail_len:].lstrip()}"
        if len(trimmed) > max_chars:
            trimmed = trimmed[:max_chars]
    else:
        trimmed = cleaned[:max_chars]

    return {
        "text": trimmed,
        "original_length": original_length,
        "final_length": len(trimmed),
        "limit": max_chars,
        "was_truncated": True,
        "ignored_chars": ignored_chars,
        "strategy": clean_strategy,
    }


def resolve_submitted_job_description(
    raw_text: Optional[str],
    *,
    client_was_truncated: Any = False,
    client_original_length: Any = None,
    client_strategy: Optional[str] = None,
    max_chars: int = JOB_DESCRIPTION_MAX_CHARS,
) -> Dict[str, Any]:
    """
    Combine server-side enforcement with client-side pre-trim metadata so if the
    student already clicked "Trim to limit" or "Keep first & last parts", the
    analysis still records that input exceeded `max_chars` originally.
    """
    strategy = str(client_strategy or "head").strip().lower()
    info = prepare_job_description(raw_text, max_chars=max_chars, strategy=strategy)
    if info["was_truncated"]:
        return info

    flag = str(client_was_truncated or "").strip().lower() in ("true", "1", "yes", "on")
    if flag:
        try:
            orig_len = int(client_original_length)
        except (TypeError, ValueError):
            orig_len = 0
        if orig_len > max_chars:
            info["was_truncated"] = True
            info["original_length"] = orig_len
            info["ignored_chars"] = orig_len - max_chars
            info["strategy"] = strategy if strategy in ("head", "head_tail") else "head"

    return info


def build_jd_truncation_metadata(jd_info: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Build serializable metadata dictionary stored inside `results['jd_truncation']`."""
    if not isinstance(jd_info, dict) or not jd_info.get("was_truncated"):
        return None
    return {
        "was_truncated": True,
        "original_length": int(jd_info.get("original_length") or 0),
        "final_length": int(jd_info.get("final_length") or 0),
        "limit": int(jd_info.get("limit") or JOB_DESCRIPTION_MAX_CHARS),
        "ignored_chars": int(jd_info.get("ignored_chars") or 0),
        "strategy": str(jd_info.get("strategy") or "head"),
    }
