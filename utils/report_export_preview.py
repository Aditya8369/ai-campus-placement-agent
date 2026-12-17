"""Lightweight report export preview builder before downloading.

Summarizes the selected analysis ID, target role/company, export format,
and included sections so students can verify or cancel before generating
the downloadable file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class ReportExportPreview:
    """Preview summary of a report export prior to file generation."""

    analysis_id: str
    target_role: str
    target_company: str
    export_format: str
    included_sections: List[str] = field(default_factory=list)
    can_proceed: bool = True
    can_cancel: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Serialize preview for UI modal or API response."""
        return {
            "analysis_id": self.analysis_id,
            "target_role": self.target_role,
            "target_company": self.target_company,
            "export_format": self.export_format,
            "included_sections": list(self.included_sections),
            "can_proceed": self.can_proceed,
            "can_cancel": self.can_cancel,
        }


def build_report_export_preview(
    analysis_record: Dict[str, Any],
    export_format: str = "pdf",
) -> ReportExportPreview:
    """Build a lightweight preview summary from an analysis record."""
    rec = analysis_record or {}
    sections = [
        key
        for key in ("ats_score", "summary", "strengths", "missing_skills", "recommendations")
        if key in rec and rec[key] is not None
    ]
    return ReportExportPreview(
        analysis_id=str(rec.get("id") or rec.get("analysis_id") or "unknown"),
        target_role=str(rec.get("target_role") or "General Role"),
        target_company=str(rec.get("target_company") or "Any Company"),
        export_format=str(export_format or "pdf").lower(),
        included_sections=sections,
        can_proceed=bool(sections),
        can_cancel=True,
    )
