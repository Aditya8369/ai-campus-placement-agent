"""
Mentor-Share Resume Anonymizer Service (#1061)
==============================================
Prepares a contact-free copy of a student's resume for sharing with seniors
and mentors for feedback. This workflow is intentionally separate from the
pre-AI-call PII redaction pipeline (`utils/pii_redactor.py`).

Capabilities:
- Detects name, email, phone number, physical/postal address, and profile links.
- Produces an anonymized copy using clear placeholders ([NAME], [EMAIL],
  [PHONE], [ADDRESS], [PROFILE_LINK]).
- Returns a structured list of every replacement so a review screen can display
  and let the student edit placeholders or toggle individual replacements.
- Exports the reviewed copy as plain text (.txt) or Markdown (.md).
- Surfaces a clear warning that automatic detection can miss items and the
  student should review the copy before sharing or exporting.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple

from utils.pii_redactor import (
    EMAIL_PATTERN,
    LINK_PATTERN,
    ADDRESS_LABEL_PATTERN,
    ADDRESS_KEYWORD_PATTERN,
    POSTAL_CODE_PATTERN,
    PINCODE_LINE_PATTERN,
    find_phone_spans,
)

logger = logging.getLogger(__name__)

MENTOR_SHARE_WARNING = (
    "Automatic detection can miss personal details (such as nicknames, "
    "unformatted addresses, or custom portfolio links). Please check the "
    "anonymized copy carefully before sharing or exporting."
)

MENTOR_PLACEHOLDERS = {
    "name": "[NAME]",
    "email": "[EMAIL]",
    "phone": "[PHONE]",
    "address": "[ADDRESS]",
    "profile_link": "[PROFILE_LINK]",
}

CATEGORY_LABELS = {
    "name": "Name",
    "email": "Email",
    "phone": "Phone Number",
    "address": "Address",
    "profile_link": "Profile Link",
    "custom": "Custom",
}

# Additional developer/social profile link patterns beyond LINK_PATTERN
EXTRA_PROFILE_LINK_PATTERN = re.compile(
    r"(?i)\b(?:leetcode\.com|hackerrank\.com|codeforces\.com|codechef\.com|"
    r"kaggle\.com|gitlab\.com|bitbucket\.org|behance\.net|dribbble\.com|"
    r"medium\.com|stackoverflow\.com|twitter\.com|x\.com)/[^\s<>\"|,)]+"
)

# Explicit Name / Location labels sometimes found at the top of resumes
NAME_LABEL_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:full\s+name|candidate\s+name|name)[ \t]*:[ \t]*([A-Za-z][A-Za-z .'-]{1,60})$"
)

LOCATION_LABEL_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:location|city|residence|hometown)[ \t]*:[ \t]*(.+)$"
)

STREET_ADDRESS_PATTERN = re.compile(
    r"(?i)\b\d+[\w\s,.-]+(?:Street|St\b|Road|Rd\b|Avenue|Ave\b|Boulevard|Blvd\b|Lane|Ln\b|Drive|Dr\b|Nagar|Colony|Layout|Sector|Block|Apartment|Apartments|Apt\b|Flat)\b"
)

HEADER_STOP_WORDS = {
    "resume", "curriculum", "vitae", "cv", "page", "email", "phone", "contact",
    "github", "linkedin", "profile", "summary", "objective", "education", "skills",
    "experience", "projects", "certifications", "portfolio", "address", "http", "https",
    "student", "studying", "college", "university", "school", "background", "work",
    "academic", "programming", "developer", "engineer", "looking", "seeking", "intern",
    "helped", "developed", "building", "passionate", "undergraduate", "graduate", "fresher",
    "software", "data", "science", "machine", "learning", "bachelor", "master",
}


def _find_line_number(text: str, needle: str) -> int:
    """Returns the 1-based line number of the first occurrence of needle in text."""
    idx = text.find(needle)
    if idx == -1:
        return 1
    return text[:idx].count("\n") + 1


def _detect_names(text: str, known_name: Optional[str] = None) -> List[str]:
    """
    Detects candidate name(s) from explicit labels, top header lines,
    and an optional known_name hint.
    """
    found: List[str] = []
    seen_lower = set()

    def _add(val: str) -> None:
        cleaned = re.sub(r"\s+", " ", val).strip(" \t.,:;|-")
        if not cleaned or len(cleaned) < 2:
            return
        if cleaned.lower() not in seen_lower:
            seen_lower.add(cleaned.lower())
            found.append(cleaned)

    if known_name and isinstance(known_name, str) and known_name.strip():
        _add(known_name)

    for m in NAME_LABEL_PATTERN.finditer(text):
        _add(m.group(1))

    # Inspect header chunk before major section headings
    first_sec = re.search(
        r"(?:^|\n)\s*(?:[#*_\-~=]+\s*)?(?:education|academic|skills|experience|work|projects|certifications|summary|objective|profile)\b",
        text,
        re.IGNORECASE,
    )
    header_chunk = text[: first_sec.start()] if first_sec else text
    lines = [line.strip() for line in header_chunk.splitlines() if line.strip()]

    for line in lines[:6]:
        clean = re.sub(r"[#*_\-~=]+", " ", line).strip()
        candidate_segment = re.sub(r"\s+", " ", clean).strip()

        if "@" in clean or re.search(r"\b\d{4,}\b", clean) or "http" in clean.lower():
            raw_segments = [s.strip() for s in re.split(r"[|•\t]|\s{2,}", clean) if s.strip()]
            matched_seg = None
            for seg in raw_segments:
                seg_clean = re.sub(r"\s+", " ", seg).strip()
                if (
                    "@" not in seg_clean
                    and not re.search(r"\b\d{3,}\b", seg_clean)
                    and "http" not in seg_clean.lower()
                ):
                    words = seg_clean.split()
                    if 2 <= len(words) <= 4:
                        matched_seg = seg_clean
                        break
            if not matched_seg:
                continue
            candidate_segment = matched_seg

        words = candidate_segment.split()
        if 2 <= len(words) <= 4:
            lower_words = [w.lower().strip(".,:;()") for w in words]
            if any(w in HEADER_STOP_WORDS for w in lower_words):
                continue
            if all(w[0].isupper() and re.match(r"^[A-Za-z.\-']+$", w) for w in words):
                _add(candidate_segment)
                break

    return found


def _detect_profile_links(text: str) -> List[str]:
    """Detects URLs and developer/social profile links."""
    links = set()
    for pat in (LINK_PATTERN, EXTRA_PROFILE_LINK_PATTERN):
        for m in pat.finditer(text):
            val = m.group(0).strip().rstrip(".,;)")
            if val:
                links.add(val)
    return sorted(links, key=len, reverse=True)


def _detect_addresses(text: str) -> List[str]:
    """Detects physical addresses, labeled locations, and postal/PIN code lines."""
    addresses: List[str] = []
    seen = set()

    def _add(val: str) -> None:
        cleaned = val.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            addresses.append(cleaned)

    for line in text.split("\n"):
        label_match = ADDRESS_LABEL_PATTERN.match(line)
        if label_match:
            _add(label_match.group(2))
            continue

        loc_match = LOCATION_LABEL_PATTERN.match(line)
        if loc_match:
            _add(loc_match.group(1))
            continue

        if PINCODE_LINE_PATTERN.search(line):
            _add(line.strip())
            continue

        if ADDRESS_KEYWORD_PATTERN.search(line) and POSTAL_CODE_PATTERN.search(line):
            _add(line.strip())
            continue

        if STREET_ADDRESS_PATTERN.search(line):
            _add(line.strip())
            continue

    return sorted(addresses, key=len, reverse=True)


def detect_mentor_share_items(
    text: str,
    known_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Scans resume text for personal contact details to hide before sharing
    with seniors or mentors: name, email, phone, address, and profile links.

    Returns a list of replacement items suitable for a review UI.
    """
    if not text or not text.strip():
        return []

    items: List[Dict[str, Any]] = []
    seen_originals = set()
    counter = 1

    def _register(category: str, original: str) -> None:
        nonlocal counter
        val = original.strip()
        if not val or val in seen_originals:
            return
        seen_originals.add(val)
        occurrences = text.count(val)
        if occurrences <= 0:
            return
        items.append({
            "id": f"rep-{counter}",
            "category": category,
            "label": CATEGORY_LABELS.get(category, "Personal Detail"),
            "original": val,
            "placeholder": MENTOR_PLACEHOLDERS.get(category, "[REDACTED]"),
            "enabled": True,
            "line_number": _find_line_number(text, val),
            "occurrences": occurrences,
        })
        counter += 1

    # Order matters for clarity in review UI and replacement safety:
    # emails & links first (so substrings aren't mismatched), then phones, addresses, names.
    for email in sorted(set(EMAIL_PATTERN.findall(text)), key=len, reverse=True):
        _register("email", email)

    for link in _detect_profile_links(text):
        _register("profile_link", link)

    for _, _, phone in find_phone_spans(text):
        _register("phone", phone)

    for addr in _detect_addresses(text):
        _register("address", addr)

    for name in _detect_names(text, known_name=known_name):
        _register("name", name)

    # Sort review list by line number so it reads top-to-bottom like the resume
    items.sort(key=lambda item: (item["line_number"], item["id"]))
    return items


def apply_mentor_replacements(
    text: str,
    replacements: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Applies student-reviewed/edited replacements to the resume text.
    Only replacements with `enabled=True` (default) and non-empty `original`
    are applied. Longer originals are replaced first to prevent partial overlap.
    """
    if not text:
        return {
            "anonymized_text": "",
            "applied_count": 0,
            "replacements": [],
            "warning": MENTOR_SHARE_WARNING,
        }

    normalized_items: List[Dict[str, Any]] = []
    for idx, rep in enumerate(replacements or [], start=1):
        if not isinstance(rep, dict):
            continue
        original = str(rep.get("original") or "")
        if not original:
            continue
        category = str(rep.get("category") or "custom")
        placeholder = str(
            rep.get("placeholder")
            if rep.get("placeholder") is not None
            else MENTOR_PLACEHOLDERS.get(category, "[REDACTED]")
        )
        enabled = bool(rep.get("enabled", True))
        normalized_items.append({
            "id": str(rep.get("id") or f"rep-{idx}"),
            "category": category,
            "label": str(rep.get("label") or CATEGORY_LABELS.get(category, "Custom")),
            "original": original,
            "placeholder": placeholder,
            "enabled": enabled,
            "line_number": int(rep.get("line_number") or _find_line_number(text, original)),
            "occurrences": int(rep.get("occurrences") or text.count(original)),
        })

    result_text = text
    applied_count = 0

    # Replace longest originals first so e.g. full URLs/addresses replace before shorter tokens
    active_sorted = sorted(
        [item for item in normalized_items if item["enabled"]],
        key=lambda item: len(item["original"]),
        reverse=True,
    )

    for item in active_sorted:
        orig = item["original"]
        placeholder = item["placeholder"]
        if orig in result_text:
            count = result_text.count(orig)
            result_text = result_text.replace(orig, placeholder)
            applied_count += count

    return {
        "anonymized_text": result_text,
        "applied_count": applied_count,
        "replacements": normalized_items,
        "warning": MENTOR_SHARE_WARNING,
    }


def anonymize_for_mentor_share(
    text: str,
    known_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    End-to-end detection + initial placeholder replacement for mentor sharing.
    """
    if not text or not text.strip():
        return {
            "success": True,
            "original_text": text or "",
            "anonymized_text": text or "",
            "replacements": [],
            "applied_count": 0,
            "counts": {k: 0 for k in MENTOR_PLACEHOLDERS},
            "warning": MENTOR_SHARE_WARNING,
        }

    replacements = detect_mentor_share_items(text, known_name=known_name)
    applied = apply_mentor_replacements(text, replacements)

    counts = {k: 0 for k in MENTOR_PLACEHOLDERS}
    for item in replacements:
        cat = item["category"]
        if cat in counts:
            counts[cat] += 1

    return {
        "success": True,
        "original_text": text,
        "anonymized_text": applied["anonymized_text"],
        "replacements": applied["replacements"],
        "applied_count": applied["applied_count"],
        "counts": counts,
        "warning": MENTOR_SHARE_WARNING,
    }


def export_mentor_share_copy(
    anonymized_text: str,
    export_format: str = "txt",
    include_header_note: bool = False,
) -> Dict[str, Any]:
    """
    Formats the reviewed anonymized resume copy for download as plain text (.txt)
    or Markdown (.md).
    """
    fmt = (export_format or "txt").strip().lower()
    if fmt in ("md", "markdown"):
        fmt = "md"
        mimetype = "text/markdown; charset=utf-8"
        extension = "md"
        content = anonymized_text or ""
        if include_header_note:
            content = (
                "<!-- Anonymized resume copy for mentor/senior feedback -->\n\n"
                + content
            )
    else:
        fmt = "txt"
        mimetype = "text/plain; charset=utf-8"
        extension = "txt"
        content = anonymized_text or ""

    return {
        "content": content,
        "format": fmt,
        "mimetype": mimetype,
        "extension": extension,
        "filename": f"Resume_Mentor_Review.{extension}",
        "warning": MENTOR_SHARE_WARNING,
    }
