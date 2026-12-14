from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional

from utils.lazy_loader import lazy_import
from utils.resume_section_parser import parse_resume_sections

_LAZY_DOCX_ATTRS = {
    "Document": ("docx", "Document"),
    "WD_ALIGN_PARAGRAPH": ("docx.enum.text", "WD_ALIGN_PARAGRAPH"),
    "Inches": ("docx.shared", "Inches"),
    "Pt": ("docx.shared", "Pt"),
    "RGBColor": ("docx.shared", "RGBColor"),
}


def __getattr__(name: str) -> Any:
    if name in _LAZY_DOCX_ATTRS:
        mod_path, attr = _LAZY_DOCX_ATTRS[name]
        obj = lazy_import(mod_path, attr)
        globals()[name] = obj
        return obj
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class ResumeBuilderError(Exception):
    """Raised when resume builder input validation fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _extract_contact_from_header(header_text: str) -> Dict[str, str]:
    lines = [ln.strip() for ln in (header_text or "").splitlines() if ln.strip()]
    full_name = lines[0] if lines else ""

    email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", header_text or "")
    phone_match = re.search(
        r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}",
        header_text or "",
    )
    linkedin_match = re.search(
        r"(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+/?",
        header_text or "",
        re.IGNORECASE,
    )
    github_match = re.search(
        r"(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9_-]+/?",
        header_text or "",
        re.IGNORECASE,
    )

    location = ""
    for line in lines[1:4]:
        if "@" not in line and "linkedin.com" not in line.lower() and "github.com" not in line.lower():
            if not phone_match or phone_match.group(0) not in line:
                location = line
                break

    return {
        "full_name": full_name[:120],
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "location": location[:120],
        "linkedin": linkedin_match.group(0) if linkedin_match else "",
        "github": github_match.group(0) if github_match else "",
    }


def _extract_certifications_block(raw_text: str) -> str:
    match = re.search(
        r"(?is)(?:^|\n)\s*(?:Certifications|Licenses\s*&\s*Certifications|Courses\s*&\s*Certifications)\s*[:\-]?\s*\n(.*?)(?=\n\s*(?:Summary|Skills|Experience|Education|Projects|Achievements)\s*[:\-]?\s*\n|\Z)",
        raw_text or "",
    )
    return match.group(1).strip() if match else ""


def extract_builder_prefill_from_analysis(analysis_record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extracts structured resume builder fields from a previously analyzed resume
    record so students do not have to re-type their profile from scratch.
    """
    empty_profile: Dict[str, Any] = {
        "source_analysis_id": "",
        "contact": {
            "full_name": "",
            "email": "",
            "phone": "",
            "location": "",
            "linkedin": "",
            "github": "",
        },
        "summary": "",
        "education": "",
        "skills": "",
        "projects": "",
        "experience": "",
        "certifications": "",
    }
    if not analysis_record:
        return empty_profile

    raw_resume = (analysis_record.get("resume_text") or "").strip()
    if not raw_resume:
        return empty_profile

    parsed = parse_resume_sections(raw_resume)
    sections = parsed.get("sections") or {}
    contact = _extract_contact_from_header(sections.get("header") or "")

    return {
        "source_analysis_id": str(analysis_record.get("id") or ""),
        "contact": contact,
        "summary": (sections.get("summary") or "").strip(),
        "education": (sections.get("education") or "").strip(),
        "skills": (sections.get("skills") or "").strip(),
        "projects": (sections.get("projects") or "").strip(),
        "experience": (sections.get("experience") or "").strip(),
        "certifications": _extract_certifications_block(raw_resume),
    }


def normalize_resume_builder_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ResumeBuilderError("Invalid resume builder payload.")

    raw_contact = payload.get("contact") if isinstance(payload.get("contact"), dict) else payload
    full_name = str(raw_contact.get("full_name") or "").strip()
    if not full_name:
        raise ResumeBuilderError("Full name is required to build and export your resume.")

    contact = {
        "full_name": full_name[:120],
        "email": str(raw_contact.get("email") or "").strip()[:120],
        "phone": str(raw_contact.get("phone") or "").strip()[:40],
        "location": str(raw_contact.get("location") or "").strip()[:120],
        "linkedin": str(raw_contact.get("linkedin") or "").strip()[:180],
        "github": str(raw_contact.get("github") or "").strip()[:180],
    }

    sections = {
        "summary": str(payload.get("summary") or "").strip()[:2500],
        "education": str(payload.get("education") or "").strip()[:3000],
        "skills": str(payload.get("skills") or "").strip()[:2500],
        "projects": str(payload.get("projects") or "").strip()[:4500],
        "experience": str(payload.get("experience") or "").strip()[:4500],
        "certifications": str(payload.get("certifications") or "").strip()[:2000],
    }

    if not any(sections.values()):
        raise ResumeBuilderError(
            "Please fill in at least one resume section (Summary, Education, Skills, Projects, Experience, or Certifications)."
        )

    return {
        "contact": contact,
        **sections,
    }


def _add_section_heading(doc: Document, title: str) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(10)
    heading.paragraph_format.space_after = Pt(3)
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(title.upper())
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(11.5)
    run.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)


def _add_section_body(doc: Document, text: str) -> None:
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        is_bullet = line.startswith(("-", "•", "*"))
        clean_line = line.lstrip("-•* ").strip() if is_bullet else line
        para = doc.add_paragraph(style="List Bullet" if is_bullet else "Normal")
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(2)
        run = para.add_run(clean_line)
        run.font.name = "Calibri"
        run.font.size = Pt(10.5)
        run.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)


def generate_single_column_docx(payload: Dict[str, Any]) -> bytes:
    """
    Compiles a clean, pure single-column ATS-friendly DOCX resume in-memory
    (zero tables, zero columns, zero floating text boxes) and returns raw bytes.
    """
    normalized = normalize_resume_builder_payload(payload)
    contact = normalized["contact"]

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)
        section.left_margin = Inches(0.65)
        section.right_margin = Inches(0.65)

    # Candidate Name Header
    name_para = doc.add_paragraph()
    name_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    name_para.paragraph_format.space_before = Pt(0)
    name_para.paragraph_format.space_after = Pt(2)
    name_run = name_para.add_run(contact["full_name"])
    name_run.bold = True
    name_run.font.name = "Calibri"
    name_run.font.size = Pt(18)
    name_run.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    # Single-line Contact Metadata Strip
    contact_parts: List[str] = [
        p
        for p in (
            contact.get("email"),
            contact.get("phone"),
            contact.get("location"),
            contact.get("linkedin"),
            contact.get("github"),
        )
        if p
    ]
    if contact_parts:
        contact_para = doc.add_paragraph()
        contact_para.paragraph_format.space_before = Pt(0)
        contact_para.paragraph_format.space_after = Pt(6)
        c_run = contact_para.add_run(" | ".join(contact_parts))
        c_run.font.name = "Calibri"
        c_run.font.size = Pt(9.5)
        c_run.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    ordered_sections = [
        ("Summary", normalized.get("summary")),
        ("Education", normalized.get("education")),
        ("Skills", normalized.get("skills")),
        ("Experience", normalized.get("experience")),
        ("Projects", normalized.get("projects")),
        ("Certifications", normalized.get("certifications")),
    ]
    for title, content in ordered_sections:
        if content:
            _add_section_heading(doc, title)
            _add_section_body(doc, content)

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
