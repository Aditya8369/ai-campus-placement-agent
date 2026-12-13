"""Resume page count, word count, section space breakdown, and experience-aware length guidance."""

from __future__ import annotations

import io
import math
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple, Union
import xml.etree.ElementTree as ET
import zipfile


SECTION_HEADINGS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("Summary", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:professional\s+)?(?:summary|objective|profile|about\s+me)\s*:?\s*$", re.IGNORECASE)),
    ("Education", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:education|academic\s+background|academics|qualifications)\s*:?\s*$", re.IGNORECASE)),
    ("Experience", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:work\s+experience|professional\s+experience|experience|employment|internships?)\s*:?\s*$", re.IGNORECASE)),
    ("Projects", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:academic\s+|key\s+|personal\s+|portfolio\s+)?projects\s*:?\s*$", re.IGNORECASE)),
    ("Skills", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:technical\s+|core\s+)?skills(?:\s*&\s*tools)?\s*:?\s*$", re.IGNORECASE)),
    ("Certifications", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:certifications?|licenses?)\s*:?\s*$", re.IGNORECASE)),
    ("Achievements", re.compile(r"^\s*(?:[#*_\-~=]+\s*)?(?:achievements?|awards?|honors?|publications?)\s*:?\s*$", re.IGNORECASE)),
)


def get_length_thresholds(
    environ: Optional[Mapping[str, str]] = None,
    overrides: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Resolve configurable resume length thresholds from environment variables (or overrides)
    without requiring code changes.
    """
    env = os.environ if environ is None else environ

    def _int_val(key: str, default: int) -> int:
        raw = env.get(key)
        if raw is None or str(raw).strip() == "":
            return default
        try:
            return max(1, int(raw))
        except (TypeError, ValueError):
            return default

    def _float_val(key: str, default: float) -> float:
        raw = env.get(key)
        if raw is None or str(raw).strip() == "":
            return default
        try:
            return max(0.0, float(raw))
        except (TypeError, ValueError):
            return default

    resolved: Dict[str, Any] = {
        "min_words": _int_val("RESUME_MIN_WORDS", 150),
        "max_words": _int_val("RESUME_MAX_WORDS", 900),
        "fresher_max_pages": _int_val("RESUME_FRESHER_MAX_PAGES", 1),
        "experienced_max_pages": _int_val("RESUME_EXPERIENCED_MAX_PAGES", 2),
        "experienced_years": _float_val("RESUME_EXPERIENCED_YEARS", 2.0),
        "words_per_page": _int_val("RESUME_WORDS_PER_PAGE", 450),
    }
    if overrides:
        for k, v in overrides.items():
            if k in resolved and v is not None:
                resolved[k] = v
    return resolved


def count_words(text: str) -> int:
    """Count word tokens in ``text``."""
    if not text or not text.strip():
        return 0
    return len(re.findall(r"\b\w+(?:[-']\w+)*\b", text))


def _read_bytes_and_ext(
    file_input: Union[str, Path, bytes, io.BytesIO, Any],
    filename: Optional[str] = None,
) -> Tuple[bytes, str]:
    ext = ""
    if filename:
        ext = Path(filename).suffix.lower()

    if isinstance(file_input, (str, Path)):
        path = Path(file_input)
        ext = ext or path.suffix.lower()
        return path.read_bytes(), ext
    if isinstance(file_input, bytes):
        return file_input, ext
    if hasattr(file_input, "read"):
        if not ext and hasattr(file_input, "filename"):
            ext = Path(str(file_input.filename)).suffix.lower()
        pos = file_input.tell() if hasattr(file_input, "tell") else None
        if hasattr(file_input, "seek"):
            file_input.seek(0)
        data = file_input.read()
        if pos is not None and hasattr(file_input, "seek"):
            file_input.seek(pos)
        return (data if isinstance(data, bytes) else str(data).encode("utf-8")), ext
    return b"", ext


def _count_pdf_pages_and_text(raw_bytes: bytes) -> Tuple[int, str]:
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        page_count = len(reader.pages)
        text_parts = [(page.extract_text() or "") for page in reader.pages]
        return max(1, page_count), "\n".join(text_parts)
    except Exception:
        # Pure-Python PDF page object fallback (/Type /Page, excluding /Type /Pages)
        raw_latin = raw_bytes.decode("latin-1", errors="ignore")
        page_matches = re.findall(r"/Type\s*/Page\b(?!s)", raw_latin)
        page_count = max(1, len(page_matches)) if page_matches else 1
        # Extract literal text blocks (...) if uncompressed
        text_chunks = re.findall(r"\(([^()]{1,300})\)", raw_latin)
        extracted = " ".join(chunk for chunk in text_chunks if any(c.isalpha() for c in chunk))
        return page_count, extracted


def _count_docx_pages_and_text(raw_bytes: bytes, words_per_page: int = 450) -> Tuple[int, str]:
    text_parts: List[str] = []
    explicit_breaks = 0
    app_pages: Optional[int] = None

    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        if "word/document.xml" in zf.namelist():
            doc_xml = zf.read("word/document.xml")
            root = ET.fromstring(doc_xml)
            for elem in root.iter():
                tag = elem.tag.split("}")[-1]
                if tag == "t" and elem.text:
                    text_parts.append(elem.text)
                elif tag == "p":
                    text_parts.append("\n")
                elif tag == "br":
                    br_type = next(
                        (v for k, v in elem.attrib.items() if k.endswith("type")),
                        "",
                    )
                    if br_type == "page":
                        explicit_breaks += 1
                elif tag == "lastRenderedPageBreak":
                    explicit_breaks += 1

        if "docProps/app.xml" in zf.namelist():
            try:
                app_root = ET.fromstring(zf.read("docProps/app.xml"))
                for elem in app_root.iter():
                    if elem.tag.split("}")[-1] == "Pages" and elem.text:
                        parsed_pages = int(elem.text.strip())
                        if parsed_pages >= 1:
                            app_pages = parsed_pages
                        break
            except Exception:
                app_pages = None

    extracted_text = re.sub(r"[ \t]+\n", "\n", " ".join(text_parts)).strip()
    total_words = count_words(extracted_text)

    if app_pages is not None:
        page_count = app_pages
    elif explicit_breaks > 0:
        page_count = explicit_breaks + 1
    else:
        page_count = max(1, math.ceil(total_words / max(1, words_per_page))) if total_words > 0 else 1

    return page_count, extracted_text


def compute_section_space_breakdown(resume_text: str) -> List[Dict[str, Any]]:
    """
    Compute word count and percentage of space used by each resume section,
    sorted descending so the largest sections appear first.
    """
    if not resume_text or not resume_text.strip():
        return []

    buckets: Dict[str, List[str]] = {}
    current_section = "Header / Other"
    buckets[current_section] = []

    for line in resume_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        matched_heading = None
        for label, pattern in SECTION_HEADINGS:
            if pattern.match(stripped):
                matched_heading = label
                break
        if matched_heading:
            current_section = matched_heading
            buckets.setdefault(current_section, [])
        else:
            buckets.setdefault(current_section, []).append(stripped)

    counts: List[Tuple[str, int]] = []
    for section_name, lines in buckets.items():
        wc = count_words("\n".join(lines))
        if wc > 0:
            counts.append((section_name, wc))

    total_words = sum(wc for _, wc in counts)
    if total_words == 0:
        return []

    breakdown = [
        {
            "section": name,
            "word_count": wc,
            "percentage": round((wc / total_words) * 100, 1),
        }
        for name, wc in counts
    ]
    breakdown.sort(key=lambda item: item["word_count"], reverse=True)
    return breakdown


def estimate_experience_years(resume_text: str) -> float:
    """
    Heuristically estimate years of professional experience from resume text.
    """
    if not resume_text:
        return 0.0

    explicit_matches = re.findall(
        r"\b(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:experience|exp)\b",
        resume_text,
        flags=re.IGNORECASE,
    )
    if explicit_matches:
        return max(float(val) for val in explicit_matches)

    if re.search(r"\b(?:senior|staff|principal|lead\s+engineer|engineering\s+manager)\b", resume_text, flags=re.IGNORECASE):
        return 4.0

    return 0.0


def analyze_resume_length(
    file_input: Optional[Union[str, Path, bytes, io.BytesIO, Any]] = None,
    *,
    resume_text: str = "",
    filename: Optional[str] = None,
    experience_years: Optional[float] = None,
    thresholds: Optional[Mapping[str, Any]] = None,
    environ: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Count pages and words for PDF/DOCX uploads (or plain text), analyze section space,
    and return experience-aware length recommendations using configurable thresholds.
    """
    cfg = get_length_thresholds(environ=environ, overrides=thresholds)
    page_count = 1
    extracted_text = resume_text or ""

    if file_input is not None:
        raw_bytes, ext = _read_bytes_and_ext(file_input, filename=filename)
        if ext == ".docx" or (not ext and raw_bytes.startswith(b"PK")):
            page_count, docx_text = _count_docx_pages_and_text(
                raw_bytes, words_per_page=cfg["words_per_page"]
            )
            if not extracted_text.strip():
                extracted_text = docx_text
        elif ext == ".pdf" or raw_bytes.startswith(b"%PDF"):
            page_count, pdf_text = _count_pdf_pages_and_text(raw_bytes)
            if not extracted_text.strip():
                extracted_text = pdf_text
        else:
            if not extracted_text.strip() and raw_bytes:
                extracted_text = raw_bytes.decode("utf-8", errors="ignore")

    word_count = count_words(extracted_text)
    if file_input is None and word_count > 0:
        page_count = max(1, math.ceil(word_count / max(1, cfg["words_per_page"])))

    inferred_years = (
        float(experience_years)
        if experience_years is not None
        else estimate_experience_years(extracted_text)
    )
    is_fresher = inferred_years < cfg["experienced_years"]
    recommended_max_pages = cfg["fresher_max_pages"] if is_fresher else cfg["experienced_max_pages"]

    if word_count < cfg["min_words"]:
        status = "too_short"
        flagged = True
        message = (
            f"Your resume has {word_count} words ({page_count} page(s)), which is shorter than the "
            f"recommended minimum of {cfg['min_words']} words. Consider adding project outcomes, technical skills, "
            "or measurable details."
        )
    elif is_fresher and (page_count > cfg["fresher_max_pages"] or word_count > cfg["max_words"]):
        status = "too_long"
        flagged = True
        message = (
            f"Your resume is {page_count} page(s) ({word_count} words). For students and freshers with little "
            f"experience, a concise {cfg['fresher_max_pages']}-page resume is recommended."
        )
    elif not is_fresher and (page_count > cfg["experienced_max_pages"] or word_count > cfg["max_words"]):
        status = "too_long"
        flagged = True
        message = (
            f"Your resume is {page_count} page(s) ({word_count} words), which exceeds the configured "
            f"{cfg['experienced_max_pages']}-page / {cfg['max_words']}-word threshold."
        )
    elif not is_fresher:
        status = "optimal"
        flagged = False
        message = (
            f"Your {page_count}-page resume ({word_count} words) is an appropriate length for an experienced candidate."
        )
    else:
        status = "optimal"
        flagged = False
        message = (
            f"Great length: {page_count} page ({word_count} words), fitting the recommended "
            f"{cfg['fresher_max_pages']}-page target for freshers."
        )

    section_breakdown = compute_section_space_breakdown(extracted_text)
    top_sections = section_breakdown[:3]

    return {
        "page_count": page_count,
        "word_count": word_count,
        "status": status,
        "flagged": flagged,
        "is_fresher": is_fresher,
        "experience_years": inferred_years,
        "recommended_max_pages": recommended_max_pages,
        "message": message,
        "section_breakdown": section_breakdown,
        "top_sections": top_sections,
        "thresholds": cfg,
    }
