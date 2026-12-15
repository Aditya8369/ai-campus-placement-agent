"""DOCX structure inspection to explain unsupported features during extraction.

Detects shapes, text boxes, SmartArt, and embedded OLE objects inside DOCX
XML so users are warned when resume content in those structures may be
omitted or partially extracted.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from typing import Any, Dict, List


UNSUPPORTED_DOCX_MARKERS: Dict[str, str] = {
    "w:txbxContent": "Text boxes",
    "v:textbox": "Legacy text boxes",
    "w:drawing": "Floating shapes or drawings",
    "v:shape": "Vector shapes",
    "w:object": "Embedded objects",
    "dgm:relIds": "SmartArt diagrams",
}


@dataclass(frozen=True)
class DOCXFeatureWarningReport:
    """Report of unsupported or partially supported DOCX structures."""

    has_warnings: bool
    detected_features: List[str] = field(default_factory=list)
    warning_message: str = ""
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize report to a JSON-friendly dictionary."""
        return {
            "has_warnings": self.has_warnings,
            "detected_features": list(self.detected_features),
            "warning_message": self.warning_message,
            "recommendations": list(self.recommendations),
        }


def inspect_docx_xml_for_unsupported_features(xml_text: str) -> DOCXFeatureWarningReport:
    """Inspect word/document.xml text for shapes, text boxes, and embedded objects."""
    if not xml_text:
        return DOCXFeatureWarningReport(has_warnings=False)

    detected: List[str] = []
    for marker, label in UNSUPPORTED_DOCX_MARKERS.items():
        if marker in xml_text and label not in detected:
            detected.append(label)

    if not detected:
        return DOCXFeatureWarningReport(has_warnings=False)

    joined = ", ".join(detected)
    return DOCXFeatureWarningReport(
        has_warnings=True,
        detected_features=detected,
        warning_message=(
            f"This DOCX contains {joined}. Text inside these structures may not be "
            "extracted like standard paragraphs."
        ),
        recommendations=[
            "Move key resume details (skills, experience, contact info) into standard paragraphs or tables.",
            "Alternatively, export the resume as a text-based PDF and verify the extracted text.",
        ],
    )


def inspect_docx_bytes_for_unsupported_features(docx_bytes: bytes) -> DOCXFeatureWarningReport:
    """Inspect a DOCX archive's word/document.xml for unsupported structures."""
    if not docx_bytes:
        return DOCXFeatureWarningReport(has_warnings=False)
    try:
        with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
            if "word/document.xml" not in archive.namelist():
                return DOCXFeatureWarningReport(has_warnings=False)
            xml_text = archive.read("word/document.xml").decode("utf-8", errors="replace")
            return inspect_docx_xml_for_unsupported_features(xml_text)
    except zipfile.BadZipFile:
        return DOCXFeatureWarningReport(has_warnings=False)
