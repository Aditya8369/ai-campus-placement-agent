"""Graceful handling for incomplete or partially populated AI analysis responses.

When a model omits one or more expected sections while returning valid data for
others, this module retains the valid sections, marks missing/invalid sections
as unavailable, and avoids failing the entire analysis when safe to do so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple


EXPECTED_ANALYSIS_SECTIONS: Tuple[str, ...] = (
    "ats_score",
    "summary",
    "strengths",
    "missing_skills",
    "recommendations",
    "section_feedback",
)

CRITICAL_SECTIONS: Tuple[str, ...] = ("ats_score", "summary")


@dataclass(frozen=True)
class SectionStatus:
    """Availability status for a single expected AI response section."""

    section: str
    available: bool
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize section status to a dictionary."""
        return {
            "section": self.section,
            "available": self.available,
            "reason": self.reason,
        }


@dataclass
class PartialAIResponseResult:
    """Normalized AI response preserving valid sections and flagging missing ones."""

    data: Dict[str, Any] = field(default_factory=dict)
    available_sections: List[str] = field(default_factory=list)
    unavailable_sections: List[str] = field(default_factory=list)
    section_statuses: List[SectionStatus] = field(default_factory=list)
    is_partial: bool = False
    is_usable: bool = True
    notice: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialize normalized response with availability metadata."""
        return {
            "data": dict(self.data),
            "available_sections": list(self.available_sections),
            "unavailable_sections": list(self.unavailable_sections),
            "section_statuses": [s.to_dict() for s in self.section_statuses],
            "is_partial": self.is_partial,
            "is_usable": self.is_usable,
            "notice": self.notice,
        }


def _is_valid_section_value(section: str, value: Any) -> Tuple[bool, str]:
    """Validate whether a section value is present and structurally usable."""
    if value is None:
        return False, "Section was omitted or null."

    if section == "ats_score":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False, "ATS score must be a numeric value."
        if value < 0 or value > 100:
            return False, "ATS score is outside the valid 0-100 range."
        return True, ""

    if section == "summary":
        if not isinstance(value, str) or not value.strip():
            return False, "Summary text is empty."
        return True, ""

    if section in ("strengths", "missing_skills", "recommendations"):
        if not isinstance(value, list):
            return False, f"Expected a list for '{section}'."
        cleaned = [item for item in value if isinstance(item, str) and item.strip()]
        if not cleaned:
            return False, f"List for '{section}' contained no usable items."
        return True, ""

    if section == "section_feedback":
        if not isinstance(value, dict) or not value:
            return False, "Section feedback must be a non-empty mapping."
        return True, ""

    if isinstance(value, str) and not value.strip():
        return False, "Text section is empty."
    if isinstance(value, (list, dict)) and not value:
        return False, "Collection section is empty."
    return True, ""


def _default_placeholder_for_section(section: str) -> Any:
    """Return a safe fallback placeholder for an unavailable section."""
    if section == "ats_score":
        return None
    if section == "summary":
        return "Summary unavailable for this run."
    if section in ("strengths", "missing_skills", "recommendations"):
        return []
    if section == "section_feedback":
        return {}
    return None


def normalize_partial_ai_response(
    raw_response: Optional[Dict[str, Any]],
    expected_sections: Sequence[str] = EXPECTED_ANALYSIS_SECTIONS,
    require_any_valid: bool = True,
) -> PartialAIResponseResult:
    """Normalize an AI response, retaining valid sections and marking missing ones."""
    payload = raw_response if isinstance(raw_response, dict) else {}
    normalized_data: Dict[str, Any] = {}
    available: List[str] = []
    unavailable: List[str] = []
    statuses: List[SectionStatus] = []

    for section in expected_sections:
        if section not in payload:
            unavailable.append(section)
            statuses.append(
                SectionStatus(section=section, available=False, reason="Section missing from AI response.")
            )
            normalized_data[section] = _default_placeholder_for_section(section)
            continue

        raw_val = payload[section]
        is_valid, reason = _is_valid_section_value(section, raw_val)
        if is_valid:
            available.append(section)
            statuses.append(SectionStatus(section=section, available=True, reason=""))
            if isinstance(raw_val, list):
                normalized_data[section] = [item.strip() for item in raw_val if isinstance(item, str) and item.strip()]
            elif isinstance(raw_val, str):
                normalized_data[section] = raw_val.strip()
            else:
                normalized_data[section] = raw_val
        else:
            unavailable.append(section)
            statuses.append(SectionStatus(section=section, available=False, reason=reason))
            normalized_data[section] = _default_placeholder_for_section(section)

    is_partial = bool(unavailable) and bool(available)
    is_usable = bool(available) if require_any_valid else True

    if not available:
        notice = "The AI response did not contain any usable analysis sections."
    elif is_partial:
        missing_str = ", ".join(unavailable)
        notice = (
            f"Some sections were unavailable in this AI response ({missing_str}). "
            "Valid sections are shown below."
        )
    else:
        notice = "All expected analysis sections were returned."

    return PartialAIResponseResult(
        data=normalized_data,
        available_sections=available,
        unavailable_sections=unavailable,
        section_statuses=statuses,
        is_partial=is_partial,
        is_usable=is_usable,
        notice=notice,
    )


def merge_partial_with_fallback(
    primary: PartialAIResponseResult,
    fallback_data: Optional[Dict[str, Any]],
) -> PartialAIResponseResult:
    """Fill unavailable sections in a PartialAIResponseResult from a fallback dict."""
    if not fallback_data or not primary.unavailable_sections:
        return primary

    merged_data = dict(primary.data)
    new_available = list(primary.available_sections)
    new_unavailable: List[str] = []
    new_statuses: List[SectionStatus] = []

    for status in primary.section_statuses:
        if status.available:
            new_statuses.append(status)
            continue
        candidate = fallback_data.get(status.section)
        is_valid, _ = _is_valid_section_value(status.section, candidate)
        if is_valid:
            merged_data[status.section] = candidate
            new_available.append(status.section)
            new_statuses.append(SectionStatus(section=status.section, available=True, reason="Filled from fallback."))
        else:
            new_unavailable.append(status.section)
            new_statuses.append(status)

    is_partial = bool(new_unavailable) and bool(new_available)
    notice = (
        "All expected analysis sections were returned."
        if not new_unavailable
        else f"Some sections remain unavailable ({', '.join(new_unavailable)})."
    )
    return PartialAIResponseResult(
        data=merged_data,
        available_sections=new_available,
        unavailable_sections=new_unavailable,
        section_statuses=new_statuses,
        is_partial=is_partial,
        is_usable=bool(new_available),
        notice=notice,
    )


def summarize_section_availability(result: PartialAIResponseResult) -> Dict[str, Any]:
    """Return a compact summary of section availability for UI badges."""
    total = len(result.available_sections) + len(result.unavailable_sections)
    completeness_pct = round((len(result.available_sections) / total) * 100.0, 1) if total else 0.0
    return {
        "available_count": len(result.available_sections),
        "unavailable_count": len(result.unavailable_sections),
        "total_sections": total,
        "completeness_percent": completeness_pct,
        "is_partial": result.is_partial,
        "is_usable": result.is_usable,
    }
