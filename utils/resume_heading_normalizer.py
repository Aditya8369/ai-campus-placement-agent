"""
Shared Resume Heading Normalization & Synonym Matching (#2073)
==============================================================
Normalizes design-heavy resume headings before synonym matching so valid
sections written with letter-spaced capitals, box-drawing dividers, decorative
symbols, numbering prefixes, or styling wrappers are reliably recognized
without breaking section order or content boundaries.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Optional, Tuple

# Canonical section keys -> synonym variants (all lowercase normalized forms)
SECTION_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "contact_info": (
        "contact",
        "contact info",
        "contact information",
        "contact details",
        "personal details",
        "personal info",
        "personal information",
        "reach me",
    ),
    "summary": (
        "summary",
        "professional summary",
        "executive summary",
        "career summary",
        "profile summary",
        "professional profile",
        "personal profile",
        "candidate profile",
        "profile",
        "about",
        "about me",
        "bio",
        "biography",
        "objective",
        "career objective",
        "professional objective",
        "career overview",
        "overview",
        "introduction",
    ),
    "education": (
        "education",
        "academic background",
        "educational background",
        "academics",
        "qualifications",
        "academic qualifications",
        "educational qualifications",
        "academic credentials",
        "academic history",
        "education & training",
        "education and training",
        "schooling",
        "degree",
        "degrees",
    ),
    "skills": (
        "skills",
        "technical skills",
        "technical proficiencies",
        "technical expertise",
        "top skills",
        "core skills",
        "key skills",
        "soft skills",
        "hard skills",
        "core competencies",
        "core competencies & tools",
        "competencies",
        "skills & tools",
        "skills and tools",
        "technical skills & tools",
        "skills & technologies",
        "skills and technologies",
        "tools & technologies",
        "tools and technologies",
        "technologies",
        "technology stack",
        "tech stack",
        "areas of expertise",
        "expertise",
        "proficiencies",
        "programming languages",
        "software skills",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "work history",
        "employment history",
        "employment",
        "career history",
        "professional background",
        "industry experience",
        "relevant experience",
        "internships",
        "internship experience",
        "internships & experience",
        "experience & internships",
        "work background",
        "positions held",
    ),
    "projects": (
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "selected projects",
        "notable projects",
        "portfolio projects",
        "portfolio",
        "technical projects",
        "software projects",
        "engineering projects",
        "capstone projects",
        "major projects",
        "relevant projects",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "certifications & licenses",
        "certifications & awards",
        "certifications & achievements",
        "achievements",
        "awards",
        "honors",
        "honours",
        "honors & awards",
        "honours & awards",
        "awards & honors",
        "awards & honours",
        "awards & achievements",
        "accomplishments",
        "publications",
        "extracurricular activities",
        "co-curricular activities",
        "activities",
    ),
}

# Build reverse lookup dictionaries
SYNONYM_TO_SECTION: Dict[str, str] = {}
COMPACT_SYNONYM_TO_SECTION: Dict[str, str] = {}
for _sec_key, _aliases in SECTION_SYNONYMS.items():
    for _alias in _aliases:
        SYNONYM_TO_SECTION[_alias] = _sec_key
        compact_key = re.sub(r"\s+", "", _alias)
        if compact_key:
            COMPACT_SYNONYM_TO_SECTION.setdefault(compact_key, _sec_key)

# Unicode invisible format/control chars to remove before decoration stripping
_ZERO_WIDTH_RE = re.compile(r"[\ufeff\u200b-\u200f\u202a-\u202e\u2060\xad]")

# Decorative symbols, box-drawing characters, arrows, stars, markdown markers, dividers
_DECORATION_EDGE_RE = re.compile(
    r"^[\s#*_~\-=+<>/\\|•·●○◆◇■□▪▫★☆✦✧▸▹►▻➢➤✓✔☑❧§※\[\]\(\)\{\}«»‹›─━│┃┄┅┆┇┈┉┊┋┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬]+"
    r"|[\s#*_~\-=+<>/\\|•·●○◆◇■□▪▫★☆✦✧▸▹►▻➢➤✓✔☑❧§※:;\[\]\(\)\{\}«»‹›─━│┃┄┅┆┇┈┉┊┋┌┐└┘├┤┬┴┼═║╔╗╚╝╠╣╦╩╬]+$"
)

# Leading numbering patterns common on designed templates: "01.", "1)", "02 -", "II."
_LEADING_NUMBERING_RE = re.compile(
    r"^(?:(?:0?\d+|[IVXLCDM]+)\s*[.)\-–—:|]+\s*)",
    re.IGNORECASE,
)

# Pure divider underline line (Setext / box border right after a heading)
DIVIDER_LINE_RE = re.compile(
    r"^[\s\-=_~─━═│┃•·●◆◇■□▪▫★☆*+]{3,}$"
)

# Inline "Heading: rest of line" split (only when colon appears early as label delimiter)
_INLINE_COLON_RE = re.compile(r"^\s*([^:\n]{1,65}?)\s*:\s*(.+)$")


def _collapse_letter_spaced_words(text: str) -> str:
    """
    Collapses letter-spaced words such as:
      - 'E X P E R I E N C E' -> 'EXPERIENCE'
      - 'W O R K   H I S T O R Y' -> 'WORK HISTORY'
      - 'E.D.U.C.A.T.I.O.N' -> 'EDUCATION'
      - 'S - K - I - L - L - S' -> 'SKILLS'
    Preserves normal multi-letter words intact.
    """
    if not text:
        return ""

    # Dotted or hyphen-joined single letters (e.g. "E.D.U.C.A.T.I.O.N" or "S-K-I-L-L-S")
    dotted_fixed = re.sub(
        r"\b(?:[A-Za-z]\s*[.\-_]\s*){2,}[A-Za-z]\b",
        lambda m: re.sub(r"[\s.\-_]+", "", m.group(0)),
        text,
    )

    # Split into coarse word-groups separated by 2+ spaces or tabs
    raw_groups = re.split(r"(?:\t|\s{2,})", dotted_fixed.strip())
    rebuilt_groups: List[str] = []

    for group in raw_groups:
        tokens = group.strip().split()
        if not tokens:
            continue
        # Only collapse single-character alphabetic tokens when at least 3 appear together
        # or all tokens are single letters (with at least 2 tokens).
        if len(tokens) >= 2 and all(len(t) == 1 and t.isalpha() for t in tokens):
            rebuilt_groups.append("".join(tokens))
        else:
            # Handle mixed segments like "W O R K & S K I L L S"
            merged: List[str] = []
            run: List[str] = []
            for tok in tokens:
                if len(tok) == 1 and tok.isalpha():
                    run.append(tok)
                else:
                    if len(run) >= 3:
                        merged.append("".join(run))
                    else:
                        merged.extend(run)
                    run = []
                    merged.append(tok)
            if len(run) >= 3:
                merged.append("".join(run))
            else:
                merged.extend(run)
            rebuilt_groups.append(" ".join(merged))

    return re.sub(r"\s+", " ", " ".join(rebuilt_groups)).strip()


def normalize_heading_text(raw_line: str) -> str:
    """
    Normalizes a candidate heading line by:
      1. Applying NFKC Unicode folding (fullwidth / styled fonts -> ASCII)
      2. Removing invisible zero-width characters
      3. Stripping outer decorative lines, symbols, brackets, and trailing colons
      4. Collapsing letter-spaced capitals while preserving word boundaries
      5. Lowercasing and normalizing internal whitespace
    """
    if not raw_line:
        return ""

    text = unicodedata.normalize("NFKC", raw_line)
    text = _ZERO_WIDTH_RE.sub("", text).strip()
    if not text or DIVIDER_LINE_RE.match(text):
        return ""

    # Strip iterative outer wrappers like "| ★ EXPERIENCE ★ |" -> "EXPERIENCE"
    prev = None
    while text != prev:
        prev = text
        text = _DECORATION_EDGE_RE.sub("", text).strip()

    if not text:
        return ""

    collapsed = _collapse_letter_spaced_words(text)
    cleaned = _DECORATION_EDGE_RE.sub("", collapsed).strip()
    cleaned = re.sub(r"\s+", " ", cleaned).lower()
    return cleaned


def _lookup_canonical_section(
    normalized: str,
    allowed_sections: Optional[Tuple[str, ...]] = None,
) -> Optional[str]:
    if not normalized:
        return None
    sec_key = SYNONYM_TO_SECTION.get(normalized)
    if sec_key is None:
        compact = normalized.replace(" ", "")
        # Compact lookup catches single-spaced letter-spaced multi-word headings like "W O R K H I S T O R Y"
        if compact in COMPACT_SYNONYM_TO_SECTION:
            sec_key = COMPACT_SYNONYM_TO_SECTION[compact]
    if sec_key and allowed_sections is not None and sec_key not in allowed_sections:
        return None
    return sec_key


def match_section_heading(
    raw_line: str,
    allowed_sections: Optional[Tuple[str, ...]] = None,
    allow_inline_colon: bool = False,
) -> Optional[Tuple[str, str]]:
    """
    Attempts to match a line as a resume section heading.

    Returns ``(canonical_section_key, inline_remainder)`` when matched, or ``None``.
    When ``allow_inline_colon`` is True, lines such as ``"Technical Skills: Python, SQL"``
    match ``("skills", "Python, SQL")`` so inline body content is preserved cleanly.
    """
    if not raw_line:
        return None

    stripped = raw_line.strip()
    if not stripped or len(stripped) > 120:
        return None

    # Do not match sentence-like lines (ending in period unless dotted initials like E.D.U.C.A.T.I.O.N)
    if stripped.endswith(".") and not re.search(r"(?:[A-Za-z]\.){2,}$", stripped):
        return None

    # Avoid misclassifying contact lines (emails / URLs) or pipe-delimited 2-col lines
    if "@" in stripped or "http://" in stripped.lower() or "https://" in stripped.lower():
        return None

    # 1. Try full standalone heading match first (only if not excessively long)
    if len(stripped) <= 90:
        norm = normalize_heading_text(stripped)
        if norm and len(norm.split()) <= 6:
            sec = _lookup_canonical_section(norm, allowed_sections=allowed_sections)
            if sec is not None:
                return sec, ""

        # 2. Try stripping numbered section prefix after outer symbols/markdown (e.g., "## 1. Education:", "01. Work History", "II - Skills")
        unwrapped = _DECORATION_EDGE_RE.sub("", unicodedata.normalize("NFKC", stripped)).strip()
        for candidate_raw in (stripped, unwrapped):
            no_num = _LEADING_NUMBERING_RE.sub("", candidate_raw).strip()
            if no_num and no_num != candidate_raw:
                norm_no_num = normalize_heading_text(no_num)
                if norm_no_num and len(norm_no_num.split()) <= 6:
                    sec = _lookup_canonical_section(norm_no_num, allowed_sections=allowed_sections)
                    if sec is not None:
                        return sec, ""

    # 3. Optional inline colon split ("T E C H N I C A L   S K I L L S: Python, SQL")
    if allow_inline_colon:
        inline_match = _INLINE_COLON_RE.match(stripped)
        if inline_match:
            prefix_raw, remainder = inline_match.group(1), inline_match.group(2).strip()
            norm_prefix = normalize_heading_text(prefix_raw)
            if norm_prefix and len(norm_prefix.split()) <= 5:
                sec = _lookup_canonical_section(norm_prefix, allowed_sections=allowed_sections)
                if sec is not None:
                    return sec, remainder
            unwrapped_prefix = _DECORATION_EDGE_RE.sub("", unicodedata.normalize("NFKC", prefix_raw)).strip()
            for candidate_prefix in (prefix_raw, unwrapped_prefix):
                no_num_prefix = _LEADING_NUMBERING_RE.sub("", candidate_prefix).strip()
                if no_num_prefix and no_num_prefix != candidate_prefix:
                    norm_no_num = normalize_heading_text(no_num_prefix)
                    if norm_no_num and len(norm_no_num.split()) <= 5:
                        sec = _lookup_canonical_section(norm_no_num, allowed_sections=allowed_sections)
                        if sec is not None:
                            return sec, remainder

    return None


def find_section_heading_matches(
    text: str,
    allowed_sections: Optional[Tuple[str, ...]] = None,
    allow_inline_colon: bool = True,
) -> List[Dict[str, object]]:
    """
    Scans text line-by-line (while tracking exact character spans) and returns
    ordered heading matches with ``key``, ``start``, ``end``, and ``matched_text``.

    Handles optional Setext divider underlines (e.g., ``WORK HISTORY\\n============``)
    by extending ``end`` past the decorative underline so section boundaries start
    cleanly at the section body.
    """
    if not text:
        return []

    matches: List[Dict[str, object]] = []
    pos = 0
    lines = text.splitlines(keepends=True)

    idx = 0
    while idx < len(lines):
        line_with_end = lines[idx]
        line_start = pos
        pos += len(line_with_end)
        raw_line = line_with_end.rstrip("\r\n")

        matched = match_section_heading(
            raw_line,
            allowed_sections=allowed_sections,
            allow_inline_colon=allow_inline_colon,
        )
        if matched is not None:
            sec_key, inline_remainder = matched
            if inline_remainder:
                # End match at the separator before inline remainder so remainder stays in body
                colon_idx = raw_line.find(":")
                if colon_idx != -1:
                    match_end = line_start + colon_idx + 1
                    while match_end < line_start + len(raw_line) and text[match_end] in " \t":
                        match_end += 1
                else:
                    match_end = line_start + len(raw_line)
            else:
                match_end = line_start + len(line_with_end)
                # Consume an immediately following decorative divider underline if present
                if idx + 1 < len(lines):
                    next_raw = lines[idx + 1].rstrip("\r\n")
                    if DIVIDER_LINE_RE.match(next_raw.strip()):
                        match_end += len(lines[idx + 1])
                        pos += len(lines[idx + 1])
                        idx += 1

            matches.append(
                {
                    "key": sec_key,
                    "start": line_start,
                    "end": match_end,
                    "matched_text": raw_line.strip(),
                }
            )
        idx += 1

    return matches


__all__ = [
    "DIVIDER_LINE_RE",
    "SECTION_SYNONYMS",
    "SYNONYM_TO_SECTION",
    "find_section_heading_matches",
    "match_section_heading",
    "normalize_heading_text",
]
