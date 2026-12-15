"""
Outdated & Space-Wasting Resume Section Detector (utils/outdated_resume_sections.py)
====================================================================================
Deterministically detects outdated or space-wasting fresher resume sections:
1. Declaration statements (e.g., "I hereby declare...", Place/Date/Signature lines)
2. Oversized hobbies / personal interests lists
3. "References available on request" lines

Explains briefly why each is optional on modern resumes and estimates the
number of resume lines saved by removing them.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple


_LINE_WIDTH_CHARS = 80

# Thresholds for flagging an oversized hobbies / interests section without
# penalizing a compact single-line interest note.
MIN_OVERSIZED_HOBBY_LINES = 4  # heading + >= 3 hobby lines (or 4+ non-empty lines)
MIN_OVERSIZED_HOBBY_ITEMS = 6
MIN_OVERSIZED_HOBBY_CHARS = 120

_DECLARATION_HEADING_RE = re.compile(r"^\s*declaration\s*:?\s*$", re.IGNORECASE)
_DECLARATION_BODY_RE = re.compile(
    r"(?:"
    r"\bi\s+(?:hereby\s+|solemnly\s+)?declare\s+(?:that|all)\b|"
    r"\bhereby\s+declare\s+that\b|"
    r"\bthe\s+(?:above|foregoing)\s+(?:information|details|particulars|statements|facts)\s+"
    r"(?:is|are)\s+(?:true|correct)\b[^.\n]{0,80}\bbest\s+of\s+my\s+knowledge\b|"
    r"\btrue\s+(?:and\s+correct\s+)?to\s+the\s+best\s+of\s+my\s+knowledge\s+and\s+belief\b"
    r")",
    re.IGNORECASE,
)
_DECLARATION_SIGNOFF_RE = re.compile(
    r"^\s*(?:place|date|signature|sign)\s*[:\-]|^\s*\(\s*signature\s*\)\s*$",
    re.IGNORECASE,
)

_REFERENCES_HEADING_RE = re.compile(r"^\s*references?\s*:?\s*$", re.IGNORECASE)
_REFERENCES_LINE_RE = re.compile(
    r"\breferences?\s*(?:will\s+be\s+|can\s+be\s+|are\s+)?(?:available|furnished|provided|supplied)\s+(?:up)?on\s+request\b",
    re.IGNORECASE,
)
_AVAILABLE_ON_REQUEST_RE = re.compile(
    r"^\s*(?:available\s+(?:up)?on\s+request|will\s+be\s+(?:available|furnished|provided)\s+(?:up)?on\s+request)\s*\.?\s*$",
    re.IGNORECASE,
)

_HOBBY_EXCLUDED_HEADING_RE = re.compile(
    r"\b(?:research|areas\s+of|technical|career|domain|academic|professional)\s+interests?\b",
    re.IGNORECASE,
)
_HOBBY_HEADING_RE = re.compile(
    r"^\s*(?:"
    r"hobbies(?:\s*(?:&|and)\s*interests)?|"
    r"interests(?:\s*(?:&|and)\s*hobbies)?|"
    r"personal\s+interests|"
    r"leisure\s+activities|"
    r"extracurricular\s+hobbies"
    r")\s*:?\s*$",
    re.IGNORECASE,
)
_HOBBY_INLINE_RE = re.compile(
    r"^\s*(?P<label>"
    r"hobbies(?:\s*(?:&|and)\s*interests)?|"
    r"interests(?:\s*(?:&|and)\s*hobbies)?|"
    r"personal\s+interests|"
    r"leisure\s+activities"
    r")\s*[:\-]\s*(?P<body>.+?)\s*$",
    re.IGNORECASE,
)

_MAJOR_SECTION_HEADING_RE = re.compile(
    r"^\s*(?:"
    r"education|academic(?:\s+details|\s+background)?|"
    r"(?:work\s+)?experience|employment|internships?|"
    r"(?:technical\s+)?skills|core\s+competencies|technologies|"
    r"projects?|key\s+projects?|academic\s+projects?|"
    r"certifications?|licenses?|achievements?|awards?|honors?|"
    r"publications?|patents?|languages?(?:\s+known)?|"
    r"personal\s+(?:details|information|profile)|"
    r"declaration|references?|summary|objective|profile|"
    r"co-?curricular(?:\s+activities)?|extra-?curricular(?:\s+activities)?|"
    r"volunteering|positions\s+of\s+responsibility"
    r")\s*:?\s*$",
    re.IGNORECASE,
)


def _split_hobby_items(text: str) -> List[str]:
    """Split hobby text into individual entries across bullets, commas, semicolons, or pipes."""
    cleaned = re.sub(r"[\u2022\u25cf\u25cb\u25aa\-\*\u00b7]+", ",", text)
    parts = [p.strip(" .;\t\r\n") for p in re.split(r"[,;/|\n]+", cleaned)]
    return [p for p in parts if p]


def _looks_like_next_heading(stripped: str) -> bool:
    """Return True if a non-empty line is likely the start of another resume section."""
    if not stripped:
        return False
    if _MAJOR_SECTION_HEADING_RE.match(stripped) or _DECLARATION_HEADING_RE.match(stripped) or _REFERENCES_HEADING_RE.match(stripped):
        return True
    words = stripped.rstrip(":").split()
    if 1 <= len(words) <= 4 and stripped.isupper() and any(ch.isalpha() for ch in stripped):
        return True
    if 1 <= len(words) <= 4 and stripped.endswith(":") and not _DECLARATION_SIGNOFF_RE.match(stripped):
        return True
    return False


def _detect_declaration(lines: List[str]) -> Optional[Dict[str, Any]]:
    """Detect a declaration statement plus optional heading and sign-off block."""
    for idx, line in enumerate(lines):
        if not _DECLARATION_BODY_RE.search(line):
            continue

        matched_indices: List[int] = []
        # Check up to 2 non-empty lines back for a "Declaration" heading
        for back in range(idx - 1, max(-1, idx - 3), -1):
            prev = lines[back].strip()
            if not prev:
                continue
            if _DECLARATION_HEADING_RE.match(prev):
                matched_indices.append(back)
            break

        matched_indices.append(idx)

        # Include immediate continuation lines belonging to the declaration sentence
        last_body_idx = idx
        if not line.rstrip().endswith("."):
            for fwd in range(idx + 1, min(len(lines), idx + 4)):
                nxt = lines[fwd].strip()
                if not nxt or _DECLARATION_SIGNOFF_RE.match(nxt) or _looks_like_next_heading(nxt):
                    break
                matched_indices.append(fwd)
                last_body_idx = fwd
                if nxt.endswith("."):
                    break

        # Include trailing Place / Date / Signature lines within 4 lines after the declaration
        for fwd in range(last_body_idx + 1, min(len(lines), last_body_idx + 6)):
            nxt = lines[fwd].strip()
            if not nxt:
                continue
            if _DECLARATION_SIGNOFF_RE.match(nxt):
                matched_indices.append(fwd)
            else:
                break

        matched_indices = sorted(set(matched_indices))
        excerpt_lines = [lines[i].strip() for i in matched_indices if lines[i].strip()]
        return {
            "type": "declaration",
            "label": "Declaration Statement",
            "matched_text": " | ".join(excerpt_lines)[:220],
            "line_numbers": [i + 1 for i in matched_indices],
            "estimated_lines_saved": len(matched_indices),
            "explanation": (
                "Modern resumes already imply accuracy without needing a formal declaration or "
                "Place/Date/Signature block. Removing it frees up space for projects or skills."
            ),
        }
    return None


def _detect_references_line(lines: List[str]) -> Optional[Dict[str, Any]]:
    """Detect 'References available on request' lines or empty placeholder References sections."""
    for idx, line in enumerate(lines):
        stripped = line.strip()
        is_direct_match = bool(_REFERENCES_LINE_RE.search(stripped))
        is_heading_match = False

        if not is_direct_match and _AVAILABLE_ON_REQUEST_RE.match(stripped):
            for back in range(idx - 1, max(-1, idx - 3), -1):
                prev = lines[back].strip()
                if not prev:
                    continue
                if _REFERENCES_HEADING_RE.match(prev):
                    is_heading_match = True
                break

        if not (is_direct_match or is_heading_match):
            continue

        matched_indices: List[int] = [idx]
        for back in range(idx - 1, max(-1, idx - 3), -1):
            prev = lines[back].strip()
            if not prev:
                continue
            if _REFERENCES_HEADING_RE.match(prev):
                matched_indices.append(back)
            break

        matched_indices = sorted(set(matched_indices))
        excerpt = " | ".join(lines[i].strip() for i in matched_indices if lines[i].strip())
        return {
            "type": "references_on_request",
            "label": "'References Available on Request' Line",
            "matched_text": excerpt[:200],
            "line_numbers": [i + 1 for i in matched_indices],
            "estimated_lines_saved": len(matched_indices),
            "explanation": (
                "Employers assume you can provide references when asked later in hiring. "
                "Stating 'references available on request' adds no new signal and wastes space."
            ),
        }
    return None


def _detect_oversized_hobbies(lines: List[str]) -> Optional[Dict[str, Any]]:
    """Detect an oversized hobbies/interests section while leaving compact 1-line interests alone."""
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or _HOBBY_EXCLUDED_HEADING_RE.search(stripped):
            continue

        inline_match = _HOBBY_INLINE_RE.match(stripped)
        if inline_match:
            body = inline_match.group("body").strip()
            items = _split_hobby_items(body)
            is_oversized = len(items) >= MIN_OVERSIZED_HOBBY_ITEMS or len(body) >= MIN_OVERSIZED_HOBBY_CHARS
            if is_oversized:
                est_lines = max(2, math.ceil(len(stripped) / _LINE_WIDTH_CHARS))
                return {
                    "type": "oversized_hobbies",
                    "label": "Oversized Hobbies Section",
                    "matched_text": stripped[:220],
                    "line_numbers": [idx + 1],
                    "estimated_lines_saved": est_lines,
                    "explanation": (
                        "Long hobby lists crowd out higher-impact skills and project outcomes. "
                        "Either drop hobbies or trim them to a compact single line (2-3 items)."
                    ),
                }
            continue

        if not _HOBBY_HEADING_RE.match(stripped):
            continue

        section_indices: List[int] = [idx]
        body_lines: List[str] = []
        consecutive_blanks = 0
        for fwd in range(idx + 1, len(lines)):
            nxt = lines[fwd].strip()
            if not nxt:
                consecutive_blanks += 1
                if consecutive_blanks >= 2 and body_lines:
                    break
                continue
            consecutive_blanks = 0
            if _looks_like_next_heading(nxt):
                break
            section_indices.append(fwd)
            body_lines.append(nxt)

        if not body_lines:
            continue

        combined_body = " ".join(body_lines)
        items = _split_hobby_items("\n".join(body_lines))
        non_empty_count = len(section_indices)

        is_oversized = (
            non_empty_count >= MIN_OVERSIZED_HOBBY_LINES
            or len(items) >= MIN_OVERSIZED_HOBBY_ITEMS
            or len(combined_body) >= MIN_OVERSIZED_HOBBY_CHARS
        )
        if not is_oversized:
            continue

        wrapped_body_lines = sum(max(1, math.ceil(len(bl) / _LINE_WIDTH_CHARS)) for bl in body_lines)
        est_lines = max(non_empty_count, 1 + wrapped_body_lines)

        excerpt = " | ".join([stripped] + body_lines[:3])
        if len(body_lines) > 3:
            excerpt += f" (+{len(body_lines) - 3} more lines)"

        return {
            "type": "oversized_hobbies",
            "label": "Oversized Hobbies Section",
            "matched_text": excerpt[:220],
            "line_numbers": [i + 1 for i in section_indices],
            "estimated_lines_saved": est_lines,
            "explanation": (
                "A multi-line hobbies section takes valuable space away from technical skills and impact. "
                "Keep interests to at most 1 compact line or remove them entirely."
            ),
        }

    return None


def detect_outdated_resume_sections(resume_text: str) -> Dict[str, Any]:
    """
    Scan extracted resume text for outdated/space-wasting sections and estimate
    the number of lines saved by removing them.

    Never raises or blocks analysis; returns empty findings for clean resumes.
    """
    text = (resume_text or "").strip()
    if not text:
        return {
            "has_findings": False,
            "finding_count": 0,
            "findings": [],
            "estimated_lines_saved": 0,
            "summary_message": "",
            "advisory_only": True,
        }

    lines = text.splitlines()
    findings: List[Dict[str, Any]] = []

    for detector in (_detect_oversized_hobbies, _detect_references_line, _detect_declaration):
        finding = detector(lines)
        if finding:
            findings.append(finding)

    total_lines_saved = sum(f["estimated_lines_saved"] for f in findings)
    if findings:
        line_word = "line" if total_lines_saved == 1 else "lines"
        summary_message = (
            f"Found {len(findings)} outdated or space-wasting section(s). "
            f"Removing them would save roughly {total_lines_saved} {line_word} of space."
        )
    else:
        summary_message = ""

    return {
        "has_findings": bool(findings),
        "finding_count": len(findings),
        "findings": findings,
        "estimated_lines_saved": total_lines_saved,
        "summary_message": summary_message,
        "advisory_only": True,
    }
