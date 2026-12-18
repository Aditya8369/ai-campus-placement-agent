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

import re
from typing import Any, Dict, Optional, Tuple

JOB_DESCRIPTION_MAX_CHARS: int = 15000
_HEAD_TAIL_SEPARATOR: str = "\n...\n"
_SENTENCE_END_RE = re.compile(r"[.!?](?=\s|$)|\n+")


def _truncate_head_at_sentence(text: str, limit: int) -> Tuple[str, bool]:
    """
    Truncate `text` within `limit` characters, snapping backward to a sentence
    boundary when one falls in the latter half (`>= 50%` of `limit`).
    """
    if len(text) <= limit:
        return text, False
    candidate = text[:limit]
    min_keep = max(1, limit // 2)

    last_end = -1
    for match in _SENTENCE_END_RE.finditer(candidate):
        end_pos = match.end()
        if end_pos >= min_keep:
            last_end = end_pos

    if last_end > 0:
        sliced = candidate[:last_end].rstrip()
        if sliced:
            return sliced, True

    return candidate, False


def _truncate_tail_at_sentence(text: str, limit: int) -> Tuple[str, bool]:
    """
    Take the trailing `limit` characters of `text`, snapping forward to a sentence
    boundary inside the first half of the slice when one exists.
    """
    if len(text) <= limit:
        return text, False
    candidate = text[-limit:]
    max_skip = limit // 2

    for match in _SENTENCE_END_RE.finditer(candidate):
        start_next = match.end()
        while start_next < len(candidate) and candidate[start_next].isspace():
            start_next += 1
        if 0 < start_next <= max_skip and start_next < len(candidate):
            return candidate[start_next:], True

    return candidate, False


def prepare_job_description(
    raw_text: Optional[str],
    *,
    max_chars: int = JOB_DESCRIPTION_MAX_CHARS,
    strategy: str = "head",
) -> Dict[str, Any]:
    """
    Validate and normalize a job description against `max_chars`.
    - Text under or equal to `max_chars` is returned unchanged with `was_truncated=False`.
    - Text over `max_chars` is trimmed at a sentence boundary where possible using
      `strategy` (`"head"` or `"head_tail"`) and records `original_length`,
      `final_length`, `used_chars`, `used_percentage`, and `ignored_chars`.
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
            "used_chars": original_length,
            "used_percentage": 100.0 if original_length > 0 else 0.0,
            "limit": max_chars,
            "was_truncated": False,
            "ignored_chars": 0,
            "strategy": "none",
            "sentence_boundary": False,
        }

    if clean_strategy == "head_tail" and max_chars > len(_HEAD_TAIL_SEPARATOR) + 10:
        usable = max_chars - len(_HEAD_TAIL_SEPARATOR)
        head_len = usable // 2
        tail_len = usable - head_len
        head_part, head_sent = _truncate_head_at_sentence(cleaned, head_len)
        tail_part, tail_sent = _truncate_tail_at_sentence(cleaned, tail_len)
        trimmed = f"{head_part.rstrip()}{_HEAD_TAIL_SEPARATOR}{tail_part.lstrip()}"
        if len(trimmed) > max_chars:
            trimmed = trimmed[:max_chars]
        sentence_used = head_sent or tail_sent
    else:
        trimmed, sentence_used = _truncate_head_at_sentence(cleaned, max_chars)

    final_len = len(trimmed)
    ignored_chars = max(0, original_length - final_len)
    used_pct = round((final_len / original_length) * 100.0, 1) if original_length > 0 else 100.0

    return {
        "text": trimmed,
        "original_length": original_length,
        "final_length": final_len,
        "used_chars": final_len,
        "used_percentage": used_pct,
        "limit": max_chars,
        "was_truncated": True,
        "ignored_chars": ignored_chars,
        "strategy": clean_strategy,
        "sentence_boundary": sentence_used,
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
            info["used_chars"] = info["final_length"]
            info["used_percentage"] = round((info["final_length"] / orig_len) * 100.0, 1)
            info["strategy"] = strategy if strategy in ("head", "head_tail") else "head"

    return info


def build_jd_truncation_metadata(jd_info: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Build serializable metadata dictionary stored inside `results['jd_truncation']`."""
    if not isinstance(jd_info, dict) or not jd_info.get("was_truncated"):
        return None
    orig_len = int(jd_info.get("original_length") or 0)
    final_len = int(jd_info.get("final_length") or 0)
    used_pct = jd_info.get("used_percentage")
    if used_pct is None and orig_len > 0:
        used_pct = round((final_len / orig_len) * 100.0, 1)
    return {
        "was_truncated": True,
        "original_length": orig_len,
        "final_length": final_len,
        "used_chars": int(jd_info.get("used_chars") or final_len),
        "used_percentage": float(used_pct or 0.0),
        "limit": int(jd_info.get("limit") or JOB_DESCRIPTION_MAX_CHARS),
        "ignored_chars": int(jd_info.get("ignored_chars") or 0),
        "strategy": str(jd_info.get("strategy") or "head"),
        "sentence_boundary": bool(jd_info.get("sentence_boundary", False)),
    }
