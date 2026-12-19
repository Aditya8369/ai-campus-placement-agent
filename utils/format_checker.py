"""
Format compatibility checker for resumes (Issue #474, ATS Formatting Problem Audit).

Rule-based inspection for PDF and document resumes evaluating ATS layout compatibility:
1. Multi-Column Layout: Detects side-by-side columns where text blocks have overlapping
   vertical ranges and distinct horizontal bands separated by gutters.
2. Tables & Grids: Detects vector line grids, table cell rectangles, or multi-column tabular rows.
3. Text Inside Images: Detects raster graphics containing text or scanned pages with low text density.
4. Headers and Footers: Detects contact details or critical info placed in header/footer margins.
5. Non-Standard Section Headings: Compares headings against standard ATS taxonomy and flags creative/non-standard names.
6. Unusual Bullet Characters: Detects decorative symbols, glyphs, arrows, stars, checkmarks, emojis, or wingdings.
Plus document length bounds (1-2 pages) and text legibility.

All problems include where they were found and how to fix them, accompanied by a top-level pass/warning/fail summary.
"""

from __future__ import annotations

import io
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from utils.lazy_loader import lazy_import

logger = logging.getLogger(__name__)

# Canonical standard headings recognized by virtually all ATS parsers
CANONICAL_HEADINGS = {
    "education", "academic background", "academics", "qualifications", "educational background",
    "experience", "work experience", "professional experience", "employment", "employment history",
    "work history", "career history", "internship experience", "internships",
    "skills", "technical skills", "core competencies", "key skills", "skills & abilities",
    "technologies", "tools & technologies", "programming languages", "technical expertise",
    "areas of expertise", "competencies",
    "projects", "personal projects", "academic projects", "key projects", "technical projects",
    "selected projects", "relevant projects",
    "certifications", "certificates", "licenses & certifications", "credentials", "professional certifications",
    "summary", "professional summary", "executive summary", "profile", "objective", "career objective",
    "about me", "personal summary",
    "awards", "honors", "awards & honors", "honors & awards", "achievements", "accomplishments",
    "publications", "research", "patents",
    "leadership", "volunteer experience", "volunteering", "extracurricular activities", "extracurriculars",
    "activities", "community involvement",
    "languages", "interests", "hobbies", "references"
}

# Mapping of non-standard / creative section headings to their ATS-canonical counterpart
NON_STANDARD_HEADINGS_MAP = {
    "arsenal": "Technical Skills",
    "toolbox": "Technical Skills",
    "tool box": "Technical Skills",
    "superpowers": "Technical Skills",
    "tech stack": "Technical Skills",
    "my stack": "Technical Skills",
    "technologies used": "Technical Skills",
    "weapons of choice": "Technical Skills",
    "skills & superpowers": "Technical Skills",
    "what i know": "Technical Skills",
    "where i've been": "Work Experience",
    "where i have been": "Work Experience",
    "my journey": "Work Experience",
    "past escapades": "Work Experience",
    "what i've done": "Work Experience",
    "what i have done": "Work Experience",
    "gigs": "Work Experience",
    "places i worked": "Work Experience",
    "places worked": "Work Experience",
    "work timeline": "Work Experience",
    "stuff i built": "Projects",
    "things i built": "Projects",
    "stuff i made": "Projects",
    "things i made": "Projects",
    "hacks": "Projects",
    "hacks & builds": "Projects",
    "creations": "Projects",
    "side quests": "Projects",
    "code creations": "Projects",
    "my story": "Professional Summary",
    "who i am": "Professional Summary",
    "the rundown": "Professional Summary",
    "elevator pitch": "Professional Summary",
    "kudos": "Awards & Honors",
    "brag sheet": "Awards & Honors",
    "brags": "Awards & Honors",
    "trophy case": "Awards & Honors",
    "brain dumps": "Publications",
    "musings": "Publications",
    "passions": "Interests",
    "random facts": "Interests",
}

# Decorative / non-standard bullet characters that ATS parsers commonly corrupt
UNUSUAL_BULLET_SYMBOLS = {
    "➔": "Right arrow",
    "➜": "Heavy right arrow",
    "➤": "Black right arrowhead",
    "➢": "Three-d right arrowhead",
    "▶": "Black right triangle",
    "►": "Black right-pointing pointer",
    "▸": "Black right small triangle",
    "→": "Right arrow",
    "⇒": "Right double arrow",
    "»": "Right double angle quote",
    "✓": "Checkmark",
    "✔": "Heavy checkmark",
    "☑": "Ballot box with check",
    "✅": "White heavy checkmark",
    "★": "Black star",
    "☆": "White star",
    "✪": "Circled star",
    "✦": "Four-pointed star",
    "✧": "White four-pointed star",
    "❖": "Diamond floral",
    "◆": "Black diamond",
    "◇": "White diamond",
    "■": "Black square",
    "□": "White square",
    "▪": "Black small square",
    "▫": "White small square",
    "🚀": "Rocket emoji",
    "💻": "Laptop emoji",
    "📌": "Pushpin emoji",
    "🎯": "Target emoji",
    "🔥": "Fire emoji",
    "💡": "Lightbulb emoji",
    "⚡": "Lightning emoji",
    "👉": "Pointing finger emoji",
}


def check_page_count(reader: PdfReader) -> Dict[str, Any]:
    """Check: Number of pages. Standard campus resumes are 1-2 pages."""
    try:
        pages = len(reader.pages)
    except Exception:
        pages = 1

    if 1 <= pages <= 2:
        return {
            "id": "page_count",
            "name": "Page Count",
            "status": "pass",
            "explanation": f"{pages} page{'s' if pages != 1 else ''} detected. Ideal length for campus placement and ATS parsing.",
            "fix": "Keep resume within 1-2 pages.",
            "value": pages,
        }
    elif pages > 2:
        return {
            "id": "page_count",
            "name": "Page Count",
            "status": "warn",
            "explanation": f"{pages} pages detected. Resumes exceeding 2 pages often face lower recruiter review rates and parser truncation.",
            "fix": "Condense your resume to 1-2 pages by trimming older projects or secondary coursework.",
            "value": pages,
        }
    else:
        return {
            "id": "page_count",
            "name": "Page Count",
            "status": "warn",
            "explanation": "No readable pages found in document.",
            "fix": "Upload a standard 1-2 page PDF resume.",
            "value": 0,
        }


def check_multi_column_layout(reader: PdfReader) -> Dict[str, Any]:
    """
    Check: Multi-column layout.
    Detects side-by-side text columns where blocks have overlapping vertical (y)
    ranges and non-overlapping horizontal (x) ranges.
    """
    multi_column_detected = False
    evidence_lines: List[str] = []
    location_details: List[str] = []

    for page_idx, page in enumerate(reader.pages):
        page_num = page_idx + 1
        try:
            width = float(page.mediabox.width)
        except Exception:
            width = 612.0

        chunks: List[Dict[str, Any]] = []

        def visitor(text, cm, tm, font_dict, font_size):
            t = (text or "").strip()
            if t:
                try:
                    x = float(cm[4] + tm[4])
                    y = float(cm[5] + tm[5])
                    chunks.append({"text": t, "x": x, "y": y, "len": len(t)})
                except Exception:
                    pass

        try:
            page.extract_text(visitor_text=visitor)
        except Exception as e:
            logger.debug(f"Visitor text extraction error on page {page_idx}: {e}")

        # Group chunks into horizontal lines (within 5 points vertically)
        lines: Dict[float, List[Dict[str, Any]]] = {}
        for ch in chunks:
            y_val = ch["y"]
            matched_y = None
            for existing_y in lines:
                if abs(existing_y - y_val) <= 5.0:
                    matched_y = existing_y
                    break
            if matched_y is None:
                matched_y = y_val
                lines[matched_y] = []
            lines[matched_y].append(ch)

        # Count lines with substantial left and right text
        concurrent_lines = 0
        date_pattern = re.compile(
            r'^(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{2,4}|\d{4}|\d{1,2}/\d{2,4}|\w+,\s*[A-Z]{2}|\w+,\s*India|\w+,\s*USA|\s*-\s*present|\s*-\s*\d{4}|\(\s*\d{4}\s*\))+$',
            re.IGNORECASE
        )

        for y_pos, line_chunks in lines.items():
            left_chunks = [c for c in line_chunks if c["x"] < width * 0.45]
            right_chunks = [c for c in line_chunks if c["x"] >= width * 0.45]

            if left_chunks and right_chunks:
                l_text = " ".join(c["text"] for c in left_chunks).strip()
                r_text = " ".join(c["text"] for c in right_chunks).strip()

                # Ignore right-aligned dates or brief metadata tags (< 20 chars matching date)
                if len(l_text) >= 10 and len(r_text) >= 15 and not date_pattern.match(r_text):
                    concurrent_lines += 1
                    if len(evidence_lines) < 3:
                        evidence_lines.append(f"Line '{l_text[:20]}...' | '{r_text[:20]}...'")

        if concurrent_lines >= 3:
            multi_column_detected = True
            location_details.append(f"Page {page_num}: {concurrent_lines} parallel text lines split across columns")
            break

        # Also check raw text for two-column vertical pipe dividers
        try:
            raw_text = page.extract_text() or ""
            pipe_lines = [l for l in raw_text.splitlines() if l.count("|") == 1 and len(l) > 25]
            if len(pipe_lines) >= 4:
                multi_column_detected = True
                location_details.append(f"Page {page_num}: {len(pipe_lines)} pipe-separated vertical split lines")
                break
        except Exception:
            pass

    where_found = location_details[0] if location_details else ("Page 1, parallel columns" if multi_column_detected else "")

    if multi_column_detected:
        return {
            "id": "multi_column",
            "name": "Single-Column Layout",
            "status": "warn",
            "explanation": "Multi-column or sidebar layout detected. Many ATS engines struggle with multi-column text and scramble reading order across columns.",
            "fix": "Switch to a clean single-column format so ATS parsers read sections sequentially top-to-bottom.",
            "where_found": where_found,
            "how_to_fix": "Switch to a clean single-column format so ATS parsers read sections sequentially top-to-bottom.",
            "value": True,
        }
    else:
        return {
            "id": "multi_column",
            "name": "Single-Column Layout",
            "status": "pass",
            "explanation": "Clean single-column structure detected. Text will be parsed in natural top-to-bottom reading order without column mixing.",
            "fix": "Maintain a linear single-column layout without sidebars or vertical columns.",
            "where_found": "",
            "how_to_fix": "Maintain a linear single-column layout without sidebars or vertical columns.",
            "value": False,
        }


def check_tables_and_grids(reader: PdfReader) -> Dict[str, Any]:
    """
    Check: Presence of tables or grid layouts.
    Detects vector line grids, table cell rectangles, and tab-separated columns.
    """
    tables_detected = False
    table_locations: List[str] = []

    for page_idx, page in enumerate(reader.pages):
        page_num = page_idx + 1
        try:
            # 1. Check content stream drawing paths for intersecting grid lines
            contents = page.get_contents()
            content_data = b""
            if contents:
                if isinstance(contents, list):
                    content_data = b"".join(c.get_data() for c in contents if hasattr(c, "get_data"))
                elif hasattr(contents, "get_data"):
                    content_data = contents.get_data()

            text_stream = content_data.decode("latin1", errors="ignore")
            h_lines = 0
            v_lines = 0
            rectangles = 0

            for line in text_stream.splitlines():
                # Line drawing path: [n] x1 y1 m x2 y2 l [S/s]
                m_line = re.search(r'([-\d.]+)\s+([-\d.]+)\s+m\s+([-\d.]+)\s+([-\d.]+)\s+l', line)
                if m_line:
                    x1, y1, x2, y2 = map(float, m_line.groups())
                    if abs(y1 - y2) <= 1.5 and abs(x1 - x2) > 25:
                        h_lines += 1
                    elif abs(x1 - x2) <= 1.5 and abs(y1 - y2) > 25:
                        v_lines += 1

                # Rectangle operator: x y w h re
                m_re = re.search(r'([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+re', line)
                if m_re:
                    w, h = float(m_re.group(3)), float(m_re.group(4))
                    if abs(w) > 20 and abs(h) > 10:
                        rectangles += 1

            # A table grid contains multiple horizontal lines AND vertical lines, or multiple cell rects
            if (h_lines >= 2 and v_lines >= 2) or rectangles >= 3:
                tables_detected = True
                table_locations.append(f"Page {page_num}: vector grid ({h_lines} horizontal, {v_lines} vertical lines, {rectangles} cell rects)")
                break

            # 2. Text layout table checks (multiple tabs or pipe-delimited grid rows)
            page_text = page.extract_text() or ""
            tab_rows = [l for l in page_text.splitlines() if l.count("\t") >= 2]
            pipe_rows = [l for l in page_text.splitlines() if l.strip().startswith("|") and l.strip().endswith("|") and l.count("|") >= 3]
            if len(tab_rows) >= 3:
                tables_detected = True
                table_locations.append(f"Page {page_num}: {len(tab_rows)} tab-delimited tabular rows")
                break
            if len(pipe_rows) >= 2:
                tables_detected = True
                table_locations.append(f"Page {page_num}: {len(pipe_rows)} pipe-delimited table rows")
                break

        except Exception as e:
            logger.debug(f"Error checking page tables: {e}")

    where_found = table_locations[0] if table_locations else ("Page 1, table grid" if tables_detected else "")

    if tables_detected:
        return {
            "id": "tables",
            "name": "Tables & Grids",
            "status": "warn",
            "explanation": "Table or grid structures detected. Complex tables often get flattened or garbled by ATS parsers, mixing up column data.",
            "fix": "Replace tables with simple bulleted lists to ensure reliable ATS extraction.",
            "where_found": where_found,
            "how_to_fix": "Replace tables with simple bulleted lists to ensure reliable ATS extraction.",
            "value": True,
        }
    else:
        return {
            "id": "tables",
            "name": "Tables & Grids",
            "status": "pass",
            "explanation": "No complex table grids detected. Information is structured cleanly as linear text.",
            "fix": "Avoid tables; use simple bullet points for education, experience, and skills.",
            "where_found": "",
            "how_to_fix": "Avoid tables; use simple bullet points for education, experience, and skills.",
            "value": False,
        }


def check_embedded_images(reader: PdfReader) -> Dict[str, Any]:
    """
    Check: Embedded images and raster graphics.
    Detects images in page.images or /XObject with /Subtype /Image.
    """
    total_images = 0
    image_locations: List[str] = []

    for page_idx, page in enumerate(reader.pages):
        page_num = page_idx + 1
        page_imgs = 0
        # 1. page.images property
        try:
            if hasattr(page, "images") and len(page.images) > 0:
                page_imgs += len(page.images)
        except Exception:
            pass

        # 2. Direct inspection of /Resources -> /XObject
        if page_imgs == 0:
            try:
                res = page.get("/Resources")
                if res and hasattr(res, "get_object"):
                    res = res.get_object()
                if res:
                    xobjects = res.get("/XObject")
                    if xobjects and hasattr(xobjects, "get_object"):
                        xobjects = xobjects.get_object()
                    if xobjects:
                        for name in xobjects:
                            obj = xobjects[name]
                            if hasattr(obj, "get_object"):
                                obj = obj.get_object()
                            if obj.get("/Subtype") == "/Image":
                                page_imgs += 1
            except Exception as e:
                logger.debug(f"Error inspecting page XObjects: {e}")

        if page_imgs > 0:
            total_images += page_imgs
            image_locations.append(f"Page {page_num}: {page_imgs} embedded image{'s' if page_imgs != 1 else ''}")

    where_found = image_locations[0] if image_locations else ("Page 1, embedded image" if total_images > 0 else "")

    if total_images > 0:
        return {
            "id": "images",
            "name": "Embedded Images",
            "status": "warn",
            "explanation": f"{total_images} embedded image{'s' if total_images != 1 else ''} or graphic icon{'s' if total_images != 1 else ''} detected. Real ATS parsers cannot read or index text, skills, or contact info trapped inside images.",
            "fix": "Replace images, profile photos, and icon graphics with selectable plain text.",
            "where_found": where_found,
            "how_to_fix": "Replace images, profile photos, and icon graphics with selectable plain text.",
            "value": total_images,
        }
    else:
        return {
            "id": "images",
            "name": "Embedded Images",
            "status": "pass",
            "explanation": "No embedded raster images or graphic icons found. All resume content is directly indexable by ATS parsers.",
            "fix": "Avoid embedding images, logos, or icon graphics in ATS resumes.",
            "where_found": "",
            "how_to_fix": "Avoid embedding images, logos, or icon graphics in ATS resumes.",
            "value": 0,
        }


def check_text_legibility(text: str, page_count: int = 1) -> Dict[str, Any]:
    """
    Check: Text legibility, density, and character encoding.
    Detects very short or garbled text extraction and corrupted font encodings.
    """
    cleaned = (text or "").strip()
    char_count = len(cleaned)
    words = cleaned.split()
    word_count = len(words)
    words_per_page = word_count / max(1, page_count)

    # Check for garbled, non-printable, or replacement characters
    garbled_chars = [c for c in cleaned if ord(c) < 32 and c not in ('\n', '\r', '\t')]
    replacement_chars = cleaned.count('\ufffd')
    total_suspicious = len(garbled_chars) + replacement_chars
    suspicious_ratio = total_suspicious / max(1, char_count)

    if char_count < 100 or word_count < 30 or words_per_page < 30:
        return {
            "id": "text_extraction",
            "name": "Text Extraction & Encoding",
            "status": "warn",
            "explanation": f"Low text density detected ({word_count} words found, ~{int(words_per_page)} words/page). Document appears image-heavy, scanned, or incompletely parsed.",
            "fix": "Export your resume directly to PDF from Microsoft Word or Google Docs with selectable text.",
            "where_found": f"Document-wide ({word_count} total words across {page_count} page(s))",
            "how_to_fix": "Export your resume directly to PDF from Microsoft Word or Google Docs with selectable text.",
            "value": {"char_count": char_count, "word_count": word_count},
        }
    elif suspicious_ratio > 0.04:
        return {
            "id": "text_extraction",
            "name": "Text Extraction & Encoding",
            "status": "warn",
            "explanation": f"Unusual or corrupted character encodings detected ({total_suspicious} garbled/unprintable characters). ATS systems may misinterpret headings or keywords.",
            "fix": "Use standard Unicode system fonts (e.g., Calibri, Arial, Times New Roman) when exporting to PDF.",
            "where_found": f"Document text stream ({total_suspicious} corrupt encoding bytes)",
            "how_to_fix": "Use standard Unicode system fonts (e.g., Calibri, Arial, Times New Roman) when exporting to PDF.",
            "value": {"suspicious_chars": total_suspicious, "ratio": round(suspicious_ratio, 3)},
        }
    else:
        return {
            "id": "text_extraction",
            "name": "Text Extraction & Encoding",
            "status": "pass",
            "explanation": f"Clean, extractable text stream detected ({word_count} words across {page_count} page{'s' if page_count != 1 else ''}). Font encoding is standard and ATS-readable.",
            "fix": "Maintain standard system fonts and export directly from your word processor.",
            "where_found": "",
            "how_to_fix": "Maintain standard system fonts and export directly from your word processor.",
            "value": {"char_count": char_count, "word_count": word_count},
        }


def check_text_inside_images(
    reader: Optional[PdfReader] = None,
    text: str = "",
    total_images: int = 0
) -> List[Dict[str, Any]]:
    """
    Check: Text inside images and scanned documents.
    Detects pages where raster images exist alongside abnormally low text density (< 30 words),
    indicating a scanned physical resume or graphic text elements that ATS cannot parse.
    """
    problems: List[Dict[str, Any]] = []

    if reader and hasattr(reader, "pages"):
        for page_idx, page in enumerate(reader.pages):
            page_num = page_idx + 1
            page_text = ""
            try:
                page_text = (page.extract_text() or "").strip()
            except Exception:
                pass
            word_count = len(page_text.split())

            # Detect images on this page
            page_img_count = 0
            try:
                if hasattr(page, "images") and len(page.images) > 0:
                    page_img_count = len(page.images)
            except Exception:
                pass
            if page_img_count == 0:
                try:
                    res = page.get("/Resources")
                    if res and hasattr(res, "get_object"):
                        res = res.get_object()
                    if res:
                        xobjects = res.get("/XObject")
                        if xobjects and hasattr(xobjects, "get_object"):
                            xobjects = xobjects.get_object()
                        if xobjects:
                            for name in xobjects:
                                obj = xobjects[name]
                                if hasattr(obj, "get_object"):
                                    obj = obj.get_object()
                                if obj.get("/Subtype") == "/Image":
                                    page_img_count += 1
                except Exception:
                    pass

            if page_img_count > 0 and word_count < 30:
                problems.append({
                    "id": "text_inside_images",
                    "category": "text_inside_images",
                    "name": "Text Inside Images / Scanned Page",
                    "severity": "fail",
                    "problem": f"Scanned page or graphic text detected: {page_img_count} image(s) found with only {word_count} extractable words. Applicant Tracking Systems cannot index text trapped inside raster images.",
                    "where_found": f"Page {page_num}: {page_img_count} image(s) with only {word_count} words",
                    "how_to_fix": "Export your resume directly to PDF from Microsoft Word or Google Docs with selectable text; never upload photos, scans, or text saved as images.",
                })
    elif total_images > 0 and len(text.split()) < 30:
        problems.append({
            "id": "text_inside_images",
            "category": "text_inside_images",
            "name": "Text Inside Images / Scanned Resume",
            "severity": "fail",
            "problem": "Scanned document or graphic text detected. The document contains raster images with very low extractable text count.",
            "where_found": f"Document text stream ({len(text.split())} words extracted)",
            "how_to_fix": "Export your resume directly to PDF from Microsoft Word or Google Docs with selectable text.",
        })

    return problems


def check_headers_and_footers(
    reader: Optional[PdfReader] = None,
    text: str = ""
) -> List[Dict[str, Any]]:
    """
    Check: Headers and Footers.
    Detects critical contact info or text located in top header margin (y > page_height - 36pt)
    or bottom footer margin (y < 36pt) that ATS engines silently strip.
    """
    problems: List[Dict[str, Any]] = []

    if reader and hasattr(reader, "pages"):
        for page_idx, page in enumerate(reader.pages):
            page_num = page_idx + 1
            try:
                page_height = float(page.mediabox.height) if hasattr(page, "mediabox") and page.mediabox else 792.0
            except Exception:
                page_height = 792.0

            chunks: List[Dict[str, Any]] = []

            def visitor(t, cm, tm, font_dict, font_size):
                st = (t or "").strip()
                if st:
                    try:
                        x = float(cm[4] + tm[4])
                        y = float(cm[5] + tm[5])
                        chunks.append({"text": st, "x": x, "y": y})
                    except Exception:
                        pass

            try:
                page.extract_text(visitor_text=visitor)
            except Exception:
                pass

            # Header zone: top margin within 35 points of the top edge
            # Footer zone: bottom margin within 35 points of the bottom edge
            header_chunks = [c for c in chunks if c["y"] > (page_height - 35.0)]
            footer_chunks = [c for c in chunks if c["y"] < 35.0]

            if header_chunks:
                header_text = " ".join(c["text"] for c in header_chunks).strip()
                if header_text and len(header_text) > 3:
                    avg_y = sum(c["y"] for c in header_chunks) / len(header_chunks)
                    problems.append({
                        "id": "headers_footers",
                        "category": "headers_footers",
                        "name": "Header Margin Text",
                        "severity": "warning",
                        "problem": f"Text or contact info located in the top header margin: '{header_text[:60]}...'. ATS engines frequently discard header margins.",
                        "where_found": f"Page {page_num}, header zone (y={avg_y:.1f}pt): '{header_text[:40]}'",
                        "how_to_fix": "Move your name, phone number, email, and LinkedIn links into the main document body instead of using document headers.",
                    })

            if footer_chunks:
                footer_text = " ".join(c["text"] for c in footer_chunks).strip()
                if footer_text and len(footer_text) > 2:
                    avg_y = sum(c["y"] for c in footer_chunks) / len(footer_chunks)
                    problems.append({
                        "id": "headers_footers",
                        "category": "headers_footers",
                        "name": "Footer Margin Text",
                        "severity": "warning",
                        "problem": f"Text or numbering located in the bottom footer margin: '{footer_text[:60]}...'.",
                        "where_found": f"Page {page_num}, footer zone (y={avg_y:.1f}pt): '{footer_text[:40]}'",
                        "how_to_fix": "Remove footer elements or move critical information into the main body; ATS parsers ignore footer margins.",
                    })

    # Plain text fallback check for running headers/footers
    if not problems and text:
        lines = text.splitlines()
        for idx, line in enumerate(lines[:4]):
            stripped = line.strip()
            if re.search(r'^(?:header\s*:|running\s+head\s*:|page\s+\d+\s+of\s+\d+)\b', stripped, re.IGNORECASE):
                problems.append({
                    "id": "headers_footers",
                    "category": "headers_footers",
                    "name": "Header Margin Text",
                    "severity": "warning",
                    "problem": f"Header marker detected: '{stripped[:50]}'. ATS parsers may fail to link content.",
                    "where_found": f"Line {idx + 1}: '{stripped[:40]}'",
                    "how_to_fix": "Place all contact info and text into the main body without using separate document headers.",
                })
        for idx, line in enumerate(lines[-4:]):
            stripped = line.strip()
            actual_line = len(lines) - 4 + idx + 1
            if re.search(r'^(?:footer\s*:|page\s+\d+\s+of\s+\d+|\d+\s*\|\s*page)\b', stripped, re.IGNORECASE):
                problems.append({
                    "id": "headers_footers",
                    "category": "headers_footers",
                    "name": "Footer Margin Text",
                    "severity": "warning",
                    "problem": f"Footer marker detected: '{stripped[:50]}'.",
                    "where_found": f"Line {actual_line}: '{stripped[:40]}'",
                    "how_to_fix": "Remove footer markers from your resume so parsers do not jumble page endings.",
                })

    return problems


def check_non_standard_headings(
    text: str,
    reader: Optional[PdfReader] = None
) -> List[Dict[str, Any]]:
    """
    Check: Non-standard section headings.
    Detects creative, unconventional, or slang section titles (e.g. 'Arsenal', 'Where I've Been',
    'Stuff I Built') and maps them to standard ATS canonical equivalents.
    """
    problems: List[Dict[str, Any]] = []
    lines = text.splitlines()

    for line_idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line or len(line) > 40:
            continue

        # Clean trailing colons and punctuation
        cleaned_heading = line.rstrip(":-–—").strip()
        norm = cleaned_heading.lower()

        # Direct match in non-standard headings dictionary
        if norm in NON_STANDARD_HEADINGS_MAP:
            suggested = NON_STANDARD_HEADINGS_MAP[norm]
            problems.append({
                "id": "non_standard_headings",
                "category": "non_standard_headings",
                "name": "Non-Standard Section Heading",
                "severity": "warning",
                "problem": f"Non-standard section heading '{cleaned_heading}' detected. ATS engines rely on standard taxonomy and may fail to identify this section.",
                "where_found": f"Line {line_idx + 1}, heading '{cleaned_heading}'",
                "how_to_fix": f"Rename '{cleaned_heading}' to standard ATS heading '{suggested}' so applicant tracking systems categorize your qualifications correctly.",
                "heading": cleaned_heading,
                "suggested_standard": suggested,
            })
            continue

        # Check for creative phrases inside short uppercase or title-case lines
        words = norm.split()
        if 1 <= len(words) <= 4:
            creative_triggers = {
                "superpowers": "Technical Skills",
                "arsenal": "Technical Skills",
                "toolbox": "Technical Skills",
                "stack": "Technical Skills",
                "escapades": "Work Experience",
                "journey": "Work Experience",
                "story": "Professional Summary",
                "creations": "Projects",
                "hacks": "Projects",
                "musings": "Publications",
                "brags": "Awards & Honors",
            }
            for trigger, suggestion in creative_triggers.items():
                if trigger in words and norm not in CANONICAL_HEADINGS:
                    problems.append({
                        "id": "non_standard_headings",
                        "category": "non_standard_headings",
                        "name": "Non-Standard Section Heading",
                        "severity": "warning",
                        "problem": f"Non-standard section heading '{cleaned_heading}' detected.",
                        "where_found": f"Line {line_idx + 1}, heading '{cleaned_heading}'",
                        "how_to_fix": f"Rename '{cleaned_heading}' to standard ATS heading '{suggestion}'.",
                        "heading": cleaned_heading,
                        "suggested_standard": suggestion,
                    })
                    break

    return problems


def check_unusual_bullets(
    text: str,
    reader: Optional[PdfReader] = None
) -> List[Dict[str, Any]]:
    """
    Check: Unusual bullet characters.
    Detects decorative symbols, glyphs, arrows, stars, checkmarks, emojis, or wingdings
    that ATS parsers misread as unprintable replacement characters or question marks.
    """
    problems: List[Dict[str, Any]] = []
    lines = text.splitlines()

    # Pattern for unusual bullets at start of line or bullet segment
    glyph_chars = "".join(re.escape(k) for k in UNUSUAL_BULLET_SYMBOLS.keys())
    bullet_regex = re.compile(rf'^\s*([{glyph_chars}])\s*(.*)')

    seen_symbols = set()

    for line_idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue

        m = bullet_regex.match(raw_line)
        if m:
            symbol = m.group(1)
            content_snippet = m.group(2).strip()[:35]
            desc = UNUSUAL_BULLET_SYMBOLS.get(symbol, "Decorative symbol")

            if symbol not in seen_symbols:
                seen_symbols.add(symbol)
                problems.append({
                    "id": "unusual_bullets",
                    "category": "unusual_bullets",
                    "name": "Unusual Bullet Character",
                    "severity": "warning",
                    "problem": f"Unusual bullet character '{symbol}' ({desc}) detected. ATS parsers frequently encode decorative glyphs as '?' or corrupt blocks.",
                    "where_found": f"Line {line_idx + 1}: glyph '{symbol}' ('{content_snippet}...')",
                    "how_to_fix": f"Replace decorative bullet '{symbol}' with a standard round bullet (•) or hyphen (-) to avoid character corruption in ATS parsers.",
                    "symbol": symbol,
                })
            continue

        # Check for Unicode Private Use Area (PUA) characters or Wingdings (U+E000 - U+F8FF)
        for char in line[:5]:
            code = ord(char)
            if 0xE000 <= code <= 0xF8FF:
                if char not in seen_symbols:
                    seen_symbols.add(char)
                    problems.append({
                        "id": "unusual_bullets",
                        "category": "unusual_bullets",
                        "name": "Unusual Bullet Character (Private Use Area / Wingdings)",
                        "severity": "warning",
                        "problem": f"Special symbol from Unicode Private Use Area (U+{code:04X}) detected. ATS parsers cannot decode non-standard font glyphs.",
                        "where_found": f"Line {line_idx + 1}: glyph U+{code:04X}",
                        "how_to_fix": "Replace special icon glyphs with standard round bullets (•) or hyphens (-).",
                        "symbol": char,
                    })

    return problems


def detect_all_formatting_problems(
    reader: Optional[PdfReader] = None,
    text: str = "",
    checks: Optional[List[Dict[str, Any]]] = None,
    total_images: int = 0
) -> List[Dict[str, Any]]:
    """
    Consolidates problem detection across all 6 ATS compatibility areas:
    1. Multi-column layouts
    2. Tables
    3. Text inside images
    4. Headers and footers
    5. Non-standard section headings
    6. Unusual bullet characters
    """
    problems: List[Dict[str, Any]] = []

    # Map existing check outcomes if provided
    check_map = {c["id"]: c for c in (checks or [])}

    # 1. Multi-column layout
    col_check = check_map.get("multi_column")
    if col_check and col_check.get("status") == "warn":
        where_col = col_check.get("where_found") or "Page 1, parallel text columns"
        problems.append({
            "id": "multi_column",
            "category": "multi_column",
            "name": "Multi-Column Layout",
            "severity": "warning",
            "problem": "Multi-column or sidebar layout detected. ATS parsers read across the full width of the page, scrambling reading order between columns.",
            "where_found": where_col,
            "how_to_fix": "Switch to a clean single-column format so ATS parsers read sections sequentially top-to-bottom.",
        })

    # 2. Tables & grids
    table_check = check_map.get("tables")
    if table_check and table_check.get("status") == "warn":
        where_table = table_check.get("where_found") or "Page 1, table grid"
        problems.append({
            "id": "tables",
            "category": "tables",
            "name": "Tables & Grids",
            "severity": "warning",
            "problem": "Table or grid structures detected. Complex tables often get flattened or garbled by ATS parsers, mixing up column data.",
            "where_found": where_table,
            "how_to_fix": "Replace tables with simple bulleted lists to ensure reliable ATS extraction.",
        })

    # 3. Text inside images
    img_problems = check_text_inside_images(reader=reader, text=text, total_images=total_images)
    if img_problems:
        problems.extend(img_problems)
    elif check_map.get("images") and check_map["images"].get("status") == "warn":
        img_check = check_map["images"]
        where_img = img_check.get("where_found") or "Page 1, embedded image"
        problems.append({
            "id": "text_inside_images",
            "category": "text_inside_images",
            "name": "Embedded Images",
            "severity": "warning",
            "problem": img_check.get("explanation", "Embedded raster images or graphic objects detected."),
            "where_found": where_img,
            "how_to_fix": "Replace images, profile photos, and icon graphics with selectable plain text.",
        })

    # 4. Headers and footers
    hf_problems = check_headers_and_footers(reader=reader, text=text)
    problems.extend(hf_problems)

    # 5. Non-standard section headings
    heading_problems = check_non_standard_headings(text=text, reader=reader)
    problems.extend(heading_problems)

    # 6. Unusual bullet characters
    bullet_problems = check_unusual_bullets(text=text, reader=reader)
    problems.extend(bullet_problems)

    return problems


def build_format_summary(
    problems: List[Dict[str, Any]],
    checks: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Builds the top-level Pass / Warning / Fail summary:
    - Fail: critical ATS incompatibilities (e.g. scanned image text, zero text extractability)
    - Warning: formatting issues detected (multi-column, tables, headers/footers, non-standard headings, unusual bullets)
    - Pass: clean ATS-friendly document with no issues detected
    """
    fail_count = sum(1 for p in problems if p.get("severity") == "fail")
    warning_count = sum(1 for p in problems if p.get("severity") == "warning")
    total_problems = len(problems)

    if fail_count > 0:
        status = "fail"
        badge = "FAIL - Critical ATS Incompatibilities Detected"
        message = (
            f"Found {fail_count} critical issue{'s' if fail_count != 1 else ''} and {warning_count} warning{'s' if warning_count != 1 else ''}. "
            "The resume contains formatting elements (such as text inside scanned images) that will likely cause ATS parsers to reject or fail indexing."
        )
    elif warning_count > 0:
        status = "warning"
        badge = "WARNING - Formatting Issues Detected"
        message = (
            f"Found {warning_count} formatting issue{'s' if warning_count != 1 else ''}. "
            "While readable, these elements (multi-column layout, tables, headers/footers, non-standard headings, or unusual bullets) risk parsing errors or data misattribution in ATS software."
        )
    else:
        status = "pass"
        badge = "PASS - ATS Compatible Layout"
        message = (
            "All ATS format compatibility checks passed. The document uses a clean single-column layout, standard section headings, standard bullet characters, and selectable body text without tables or graphic text."
        )

    categories_with_issues = set(p.get("category", "") for p in problems)
    passed_categories = max(0, 6 - len(categories_with_issues))

    return {
        "status": status,
        "badge": badge,
        "message": message,
        "counts": {
            "total_problems": total_problems,
            "fail": fail_count,
            "warning": warning_count,
            "pass": passed_categories,
        },
        "has_issues": total_problems > 0,
    }


def check_pdf_format_compatibility(file_input: Union[str, bytes, io.BytesIO, Path]) -> Dict[str, Any]:
    """
    Main rule-based ATS format compatibility checker for PDF documents.
    Evaluates:
    - Multi-column layouts
    - Tables & grids
    - Text inside images / scanned documents
    - Headers and footers
    - Non-standard section headings
    - Unusual bullet characters
    Returns problem locations, actionable fixes, and top-level pass/warning/fail summary.
    """
    PdfReader = lazy_import("PyPDF2", "PdfReader")
    try:
        reader = None
        if isinstance(file_input, (str, Path)):
            if not os.path.exists(file_input):
                return _fallback_text_check("")
            reader = PdfReader(str(file_input))
        elif isinstance(file_input, (bytes, bytearray)):
            reader = PdfReader(io.BytesIO(file_input))
        elif hasattr(file_input, "read") and hasattr(file_input, "seek"):
            pos = file_input.tell()
            reader = PdfReader(file_input)
            file_input.seek(pos)
        else:
            return _fallback_text_check("")

        if getattr(reader, "is_encrypted", False):
            return _fallback_text_check("")

        # Extract text across all pages
        full_text = ""
        for page in reader.pages:
            try:
                t = page.extract_text() or ""
                full_text += t + "\n"
            except Exception:
                pass

        c_page = check_page_count(reader)
        c_col = check_multi_column_layout(reader)
        c_tables = check_tables_and_grids(reader)
        c_img = check_embedded_images(reader)
        c_text = check_text_legibility(full_text, page_count=len(reader.pages))

        checks = [c_page, c_col, c_tables, c_img, c_text]
        warn_count = sum(1 for c in checks if c["status"] == "warn")
        passed_count = sum(1 for c in checks if c["status"] == "pass")
        score_percentage = round((passed_count / len(checks)) * 100)

        # Detect problems across all 6 required categories
        total_imgs = c_img.get("value", 0) if isinstance(c_img.get("value"), int) else 0
        problems = detect_all_formatting_problems(
            reader=reader,
            text=full_text,
            checks=checks,
            total_images=total_imgs
        )

        # Generate summary (pass, warning, or fail)
        summary = build_format_summary(problems, checks)

        # overall_status aligns with tests: "pass", "warn", or "fail"
        overall_status = "fail" if summary["status"] == "fail" else ("warn" if summary["status"] == "warning" else "pass")

        # Include page-level diagnostics if available (#597)
        page_issues_report = None
        try:
            from utils.pdf_page_issue_detector import analyze_pdf_page_issues
            page_issues_report = analyze_pdf_page_issues(file_input)
        except Exception as p_err:
            logger.debug(f"Could not compute page level issues: {p_err}")

        # Audit PDF hyperlink annotations vs plain-text URLs offline (#1242)
        link_audit = None
        try:
            from utils.pdf_link_inspector import audit_pdf_resume_links
            link_audit = audit_pdf_resume_links(file_input, extracted_text=full_text)
        except Exception as link_err:
            logger.debug(f"Could not audit PDF link annotations: {link_err}")

        return {
            "summary": summary,
            "problems": problems,
            "overall_status": overall_status,
            "passed_count": passed_count,
            "warn_count": warn_count,
            "total_checks": len(checks),
            "score_percentage": score_percentage,
            "checks": checks,
            "page_level_issues": page_issues_report,
            "link_audit": link_audit,
        }

    except Exception as exc:
        logger.warning(f"Error checking PDF format compatibility: {exc}")
        return _fallback_text_check("")


_UPLOAD_FORMAT_CACHE: Dict[str, Dict[str, Any]] = {}
_MAX_UPLOAD_FORMAT_CACHE = 256


def cache_upload_format_compatibility(file_uuid: Optional[str], report: Optional[Dict[str, Any]]) -> None:
    """Cache precomputed format compatibility report (e.g., before temp DOCX cleanup)."""
    if not file_uuid or not isinstance(report, dict):
        return
    if len(_UPLOAD_FORMAT_CACHE) >= _MAX_UPLOAD_FORMAT_CACHE:
        oldest_key = next(iter(_UPLOAD_FORMAT_CACHE), None)
        if oldest_key is not None:
            _UPLOAD_FORMAT_CACHE.pop(oldest_key, None)
    _UPLOAD_FORMAT_CACHE[str(file_uuid)] = report


def pop_cached_upload_format_compatibility(file_uuid: Optional[str]) -> Optional[Dict[str, Any]]:
    """Retrieve and consume a precomputed upload format compatibility report if available."""
    if not file_uuid:
        return None
    return _UPLOAD_FORMAT_CACHE.pop(str(file_uuid), None)


def check_resume_format_compatibility(
    file_or_text: Union[str, bytes, io.BytesIO, Path],
    extracted_text: Optional[str] = None
) -> Dict[str, Any]:
    """
    Universal format compatibility entrypoint. Routes PDF files to check_pdf_format_compatibility,
    and handles Word (.docx) or pasted text gracefully.
    """
    if isinstance(file_or_text, (str, Path)):
        s_path = str(file_or_text).lower()
        if s_path.endswith(".pdf") and os.path.exists(file_or_text):
            return check_pdf_format_compatibility(file_or_text)
        elif s_path.endswith(".docx") and os.path.exists(file_or_text):
            return _check_docx_format_compatibility(str(file_or_text))
        elif not os.path.exists(file_or_text):
            # Treat as raw text
            return _fallback_text_check(str(file_or_text))

    if isinstance(file_or_text, (bytes, bytearray)):
        if file_or_text[:5] == b"%PDF-":
            return check_pdf_format_compatibility(file_or_text)
        if file_or_text[:2] == b"PK":
            return _check_docx_format_compatibility(bytes(file_or_text))

    return _fallback_text_check(extracted_text or "")


def _count_docx_tables_fallback(docx_source: Union[str, bytes, bytearray, Path]) -> int:
    import zipfile
    import xml.etree.ElementTree as ET

    try:
        zf_ctx = (
            zipfile.ZipFile(io.BytesIO(docx_source), "r")
            if isinstance(docx_source, (bytes, bytearray))
            else zipfile.ZipFile(os.fspath(docx_source), "r")
        )
        with zf_ctx as zf:
            if "word/document.xml" not in zf.namelist():
                return 0
            root = ET.fromstring(zf.read("word/document.xml"))
            return sum(1 for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "tbl")
    except Exception:
        return 0


def _check_docx_format_compatibility(docx_source: Union[str, bytes, bytearray, Path]) -> Dict[str, Any]:
    """Rule-based check for Word .docx documents, including hidden/white/tiny text audit (#2072)."""
    try:
        from utils.docx_hidden_text_detector import inspect_docx_hidden_text

        hidden_report = inspect_docx_hidden_text(docx_source)
        full_text = hidden_report.get("visible_text") or ""

        tables_count = 0
        try:
            import docx

            doc_arg: Any = io.BytesIO(docx_source) if isinstance(docx_source, (bytes, bytearray)) else os.fspath(docx_source)
            doc = docx.Document(doc_arg)
            tables_count = len(doc.tables)
            if not full_text:
                full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except ImportError:
            tables_count = _count_docx_tables_fallback(docx_source)

        word_count = len(full_text.split())
        est_pages = max(1, round(word_count / 450)) if word_count > 0 else 1

        c_page = {
            "id": "page_count",
            "name": "Page Count",
            "status": "pass" if est_pages <= 2 else "warn",
            "explanation": f"Estimated ~{est_pages} page(s) based on {word_count} words.",
            "fix": "Keep resume within 1-2 pages.",
            "value": est_pages,
        }
        c_col = {
            "id": "multi_column",
            "name": "Single-Column Layout",
            "status": "pass",
            "explanation": "Standard document linear paragraph layout detected.",
            "fix": "Maintain a linear single-column layout without sidebars.",
            "value": False,
        }
        c_tables = {
            "id": "tables",
            "name": "Tables & Grids",
            "status": "warn" if tables_count > 0 else "pass",
            "explanation": f"{tables_count} table(s) found in document." if tables_count > 0 else "No table grids detected.",
            "fix": "Replace tables with bulleted lists to ensure reliable ATS extraction.",
            "where_found": f"Document body: {tables_count} table(s) detected" if tables_count > 0 else "",
            "how_to_fix": "Replace tables with bulleted lists to ensure reliable ATS extraction.",
            "value": tables_count > 0,
        }
        c_img = {
            "id": "images",
            "name": "Embedded Images",
            "status": "pass",
            "explanation": "No embedded raster images detected in document text.",
            "fix": "Avoid embedding images, logos, or icon graphics.",
            "value": 0,
        }
        c_text = check_text_legibility(full_text, page_count=est_pages)

        hidden_detected = bool(hidden_report.get("detected"))
        affected_chars = int(hidden_report.get("affected_chars") or 0)
        c_hidden = {
            "id": "hidden_text",
            "name": "Hidden or Invisible Text",
            "status": "warn" if hidden_detected else "pass",
            "explanation": hidden_report.get("summary", "No hidden text detected."),
            "fix": (
                "Remove white/near-background, tiny (< 5 pt), or hidden-attribute text so "
                "recruiters and ATS parsers evaluate only visible qualifications."
            ),
            "affected_chars": affected_chars,
            "value": hidden_detected,
        }

        checks = [c_page, c_col, c_tables, c_img, c_text, c_hidden]
        warn_count = sum(1 for c in checks if c["status"] == "warn")
        passed_count = sum(1 for c in checks if c["status"] == "pass")

        problems = detect_all_formatting_problems(reader=None, text=full_text, checks=checks, total_images=0)
        if hidden_detected:
            problems.append({
                "id": "hidden_text",
                "category": "hidden_text",
                "name": "Hidden or Invisible Text Detected",
                "severity": "warning",
                "affected_chars": affected_chars,
                "hidden_run_count": int(hidden_report.get("hidden_run_count") or 0),
                "categories": hidden_report.get("categories", {}),
                "reasons": list(hidden_report.get("reasons", [])),
                "risk_explanation": hidden_report.get("risk_explanation", ""),
                "problem": hidden_report.get("summary", ""),
                "where_found": (
                    f"DOCX run formatting: {'; '.join(hidden_report.get('reasons', []))} "
                    f"({affected_chars} characters affected)"
                ),
                "how_to_fix": (
                    "Remove hidden keyword stuffing, tiny (< 5 pt) text, and white/near-background "
                    "font colors; present all relevant skills cleanly in visible sections."
                ),
            })

        summary = build_format_summary(problems, checks)
        overall_status = "fail" if summary["status"] == "fail" else ("warn" if summary["status"] == "warning" else "pass")

        return {
            "summary": summary,
            "problems": problems,
            "overall_status": overall_status,
            "passed_count": passed_count,
            "warn_count": warn_count,
            "total_checks": len(checks),
            "score_percentage": round((passed_count / len(checks)) * 100),
            "checks": checks,
            "hidden_text_audit": {
                k: v for k, v in hidden_report.items() if k != "visible_text"
            },
        }
    except Exception as e:
        logger.warning(f"Error checking DOCX format: {e}")
        return _fallback_text_check("")


def _fallback_text_check(text: str) -> Dict[str, Any]:
    """Default fallback when raw text is supplied without PDF/DOCX structure."""
    words = (text or "").split()
    word_count = len(words)
    est_pages = max(1, round(word_count / 450)) if word_count > 0 else 1

    c_page = {
        "id": "page_count",
        "name": "Page Count",
        "status": "pass" if est_pages <= 2 else "warn",
        "explanation": f"Estimated {est_pages} page(s) based on {word_count} words.",
        "fix": "Keep resume within 1-2 pages.",
        "value": est_pages,
    }
    c_col = {
        "id": "multi_column",
        "name": "Single-Column Layout",
        "status": "pass",
        "explanation": "Single-column linear text provided.",
        "fix": "Maintain a linear single-column layout without sidebars.",
        "value": False,
    }
    c_tables = {
        "id": "tables",
        "name": "Tables & Grids",
        "status": "pass",
        "explanation": "No table structures detected in raw text.",
        "fix": "Avoid tables; use simple bullet points.",
        "value": False,
    }
    c_img = {
        "id": "images",
        "name": "Embedded Images",
        "status": "pass",
        "explanation": "No embedded images in plain text.",
        "fix": "Avoid embedding images, logos, or icon graphics.",
        "value": 0,
    }
    c_text = check_text_legibility(text, page_count=est_pages)

    checks = [c_page, c_col, c_tables, c_img, c_text]
    warn_count = sum(1 for c in checks if c["status"] == "warn")
    passed_count = sum(1 for c in checks if c["status"] == "pass")

    problems = detect_all_formatting_problems(reader=None, text=text, checks=checks, total_images=0)
    summary = build_format_summary(problems, checks)
    overall_status = "fail" if summary["status"] == "fail" else ("warn" if summary["status"] == "warning" else "pass")

    return {
        "summary": summary,
        "problems": problems,
        "overall_status": overall_status,
        "passed_count": passed_count,
        "warn_count": warn_count,
        "total_checks": len(checks),
        "score_percentage": round((passed_count / len(checks)) * 100),
        "checks": checks,
    }

ATS_LAYOUT_WARNING_MESSAGE = (
    "Multi-column or table-based layout detected in extracted resume text "
    "(e.g., interleaved columns or out-of-order section headings). "
    "Many Applicant Tracking Systems (ATS) read left-to-right across columns and may scramble "
    "your sections. Consider using a clean single-column layout for reliable parsing."
)


def detect_text_layout_anomalies(text: str) -> Dict[str, Any]:
    """
    Lightweight heuristic to detect multi-column or table-based layout artifacts
    directly from extracted resume text (Issue #1802):
    1. Multiple section headings on the same line (side-by-side columns).
    2. Interleaved column rows (pipe dividers, tabs, or >= 4-space gutters).
    3. Out-of-order section headings (e.g., Experience/Projects before Summary/Education).
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return {"detected": False, "reasons": [], "warning": ""}

    lines = [line for line in cleaned.splitlines() if line.strip()]
    reasons: List[str] = []

    heading_words = (
        "summary", "objective", "education", "experience", "work experience",
        "skills", "technical skills", "projects", "certifications", "achievements", "contact"
    )
    same_line_headings = 0
    for line in lines:
        low = line.lower()
        parts = [p.strip(" :-–—•|") for p in re.split(r"\s{3,}|\t|\|", low) if p.strip()]
        if len(parts) >= 2:
            matched_headers = [p for p in parts if p in heading_words]
            if len(matched_headers) >= 2:
                same_line_headings += 1

    if same_line_headings >= 1:
        reasons.append(f"{same_line_headings} line(s) contain multiple side-by-side section headings")

    interleaved_rows = 0
    date_suffix_re = re.compile(
        r"^(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{2,4}|\d{4}|present|current|\d{1,2}/\d{2,4}|[-–—\s/()]+)+$",
        re.IGNORECASE,
    )
    for line in lines:
        stripped = line.strip()
        if "\t" in stripped and len([c for c in stripped.split("\t") if c.strip()]) >= 2:
            interleaved_rows += 1
            continue
        if stripped.count("|") == 1:
            left, right = [p.strip() for p in stripped.split("|", 1)]
            if len(left) >= 12 and len(right) >= 12 and not date_suffix_re.match(right):
                interleaved_rows += 1
                continue
        m_gap = re.search(r"^(.{12,}?)\s{4,}(.{12,})$", stripped)
        if m_gap:
            right_col = m_gap.group(2).strip()
            if not date_suffix_re.match(right_col):
                interleaved_rows += 1

    if interleaved_rows >= 3:
        reasons.append(f"{interleaved_rows} interleaved multi-column/tabular text lines detected")

    section_rank_map = {
        "summary": 1, "professional summary": 1, "objective": 1, "profile": 1,
        "education": 2, "academic background": 2, "academics": 2,
        "skills": 3, "technical skills": 3,
        "experience": 4, "work experience": 4, "professional experience": 4, "internships": 4,
        "projects": 5, "personal projects": 5, "academic projects": 5,
    }
    observed_sections: List[Tuple[str, int]] = []
    for line in lines:
        norm = line.strip().rstrip(":-–—").strip().lower()
        if norm in section_rank_map:
            observed_sections.append((norm, section_rank_map[norm]))

    if len(observed_sections) >= 3:
        ranks = [r for _, r in observed_sections]
        if ranks[0] >= 4 and any(r <= 2 for r in ranks[1:]):
            reasons.append(
                f"Out-of-order section headings detected ('{observed_sections[0][0]}' appears before '{observed_sections[1][0]}')"
            )

    detected = len(reasons) > 0
    return {
        "detected": detected,
        "reasons": reasons,
        "warning": ATS_LAYOUT_WARNING_MESSAGE if detected else "",
    }
def get_or_compute_format_compatibility(analysis_record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Retrieves stored format_compatibility or computes it dynamically if missing.
    Ensures 'summary' and 'problems' keys are populated.
    """
    if not isinstance(analysis_record, dict):
        return _fallback_text_check("")

    fc = analysis_record.get("format_compatibility")
    if not fc:
        results = analysis_record.get("results")
        if isinstance(results, dict) and results.get("format_compatibility"):
            fc = results["format_compatibility"]

    if fc and isinstance(fc, dict):
        # Backfill summary and problems if missing from cached record
        if "problems" not in fc or "summary" not in fc:
            problems = detect_all_formatting_problems(
                reader=None,
                text=analysis_record.get("resume_text", ""),
                checks=fc.get("checks", [])
            )
            fc["problems"] = problems
            fc["summary"] = build_format_summary(problems, fc.get("checks", []))
        return fc

    # Check if upload file exists in UPLOAD_FOLDER
    file_id = analysis_record.get("id") or analysis_record.get("file_uuid")
    fname = analysis_record.get("resume_filename") or ""
    try:
        import config
        upload_folder = getattr(config, "UPLOAD_FOLDER", "uploads")
        if file_id and fname:
            from werkzeug.utils import secure_filename
            target_path = os.path.join(upload_folder, secure_filename(f"{file_id}_{fname}"))
            if os.path.exists(target_path):
                return check_resume_format_compatibility(target_path)
    except Exception:
        pass

    # Fallback to resume text
    resume_text = analysis_record.get("resume_text") or (analysis_record.get("results", {}).get("extracted_resume_text") if isinstance(analysis_record.get("results"), dict) else "")
    return _fallback_text_check(resume_text or "")
