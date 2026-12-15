"""Unicode-safe resume text normalization and preservation utilities.

Ensures accented characters (e.g., José, naïve, résumé) and non-Latin scripts
(e.g., Devanagari, CJK, Cyrillic, Arabic) are preserved without lossy ASCII
stripping or mojibake during extraction, analysis, and report generation.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional


CONTROL_CHAR_REGEX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
ZERO_WIDTH_REGEX = re.compile(r"[\u200b\u200c\u200d\ufeff]")
MULTI_SPACE_REGEX = re.compile(r"[ \t]+")
MULTI_NEWLINE_REGEX = re.compile(r"\n{3,}")

MOJIBAKE_REPLACEMENTS: Dict[str, str] = {
    "â€™": "'",
    "â€˜": "'",
    "â€œ": '"',
    "â€": '"',
    "â€“": "–",
    "â€”": "—",
    "Ã©": "é",
    "Ã¨": "è",
    "Ã¡": "á",
    "Ã±": "ñ",
    "Ã¼": "ü",
    "Ã¶": "ö",
}


@dataclass(frozen=True)
class UnicodePreservationReport:
    """Summary of Unicode characters and scripts preserved in resume text."""

    original_length: int
    normalized_length: int
    non_ascii_count: int
    detected_scripts: List[str] = field(default_factory=list)
    mojibake_fixed: int = 0
    control_chars_removed: int = 0

    def to_dict(self) -> Dict[str, object]:
        """Serialize report to a JSON-friendly dictionary."""
        return {
            "original_length": self.original_length,
            "normalized_length": self.normalized_length,
            "non_ascii_count": self.non_ascii_count,
            "detected_scripts": list(self.detected_scripts),
            "mojibake_fixed": self.mojibake_fixed,
            "control_chars_removed": self.control_chars_removed,
        }


def decode_bytes_preserving_unicode(raw_bytes: bytes) -> str:
    """Decode raw bytes into UTF-8 text without stripping non-ASCII characters."""
    if not raw_bytes:
        return ""
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def repair_common_mojibake(text: str) -> str:
    """Repair common UTF-8-as-Latin-1 mojibake sequences while keeping valid Unicode."""
    if not text:
        return ""
    repaired = text
    for bad, good in MOJIBAKE_REPLACEMENTS.items():
        if bad in repaired:
            repaired = repaired.replace(bad, good)
    return repaired


def normalize_resume_text_unicode(text: str) -> str:
    """Normalize resume text using NFC while preserving all supported Unicode characters."""
    if not text:
        return ""

    repaired = repair_common_mojibake(text)
    cleaned = repaired.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = CONTROL_CHAR_REGEX.sub("", cleaned)
    cleaned = ZERO_WIDTH_REGEX.sub("", cleaned)
    cleaned = unicodedata.normalize("NFC", cleaned)

    lines = [MULTI_SPACE_REGEX.sub(" ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    joined = MULTI_NEWLINE_REGEX.sub("\n\n", joined)
    return joined.strip()


def detect_unicode_scripts(text: str) -> List[str]:
    """Identify distinct Unicode script families present in the text."""
    if not text:
        return []
    scripts = set()
    for ch in text:
        if ch.isspace() or ch.isascii():
            continue
        name = unicodedata.name(ch, "")
        if not name:
            continue
        first_word = name.split()[0]
        if first_word in ("LATIN", "DEVANAGARI", "CYRILLIC", "ARABIC", "CJK", "HIRAGANA", "KATAKANA", "HANGUL", "GREEK", "TAMIL", "BENGALI", "TELUGU"):
            scripts.add(first_word.title() if first_word != "CJK" else "CJK")
        else:
            scripts.add("Other Unicode")
    return sorted(scripts)


def analyze_unicode_preservation(text: str) -> UnicodePreservationReport:
    """Normalize text and return a report of preserved Unicode content."""
    raw = text or ""
    repaired = repair_common_mojibake(raw)
    mojibake_count = sum(raw.count(bad) for bad in MOJIBAKE_REPLACEMENTS if bad in raw)
    control_count = len(CONTROL_CHAR_REGEX.findall(repaired)) + len(ZERO_WIDTH_REGEX.findall(repaired))

    normalized = normalize_resume_text_unicode(raw)
    non_ascii = sum(1 for ch in normalized if ord(ch) > 127)
    scripts = detect_unicode_scripts(normalized)

    return UnicodePreservationReport(
        original_length=len(raw),
        normalized_length=len(normalized),
        non_ascii_count=non_ascii,
        detected_scripts=scripts,
        mojibake_fixed=mojibake_count,
        control_chars_removed=control_count,
    )


def safe_unicode_json_dumps(payload: Dict[str, object]) -> str:
    """Serialize a dictionary to JSON with ensure_ascii=False so Unicode is preserved."""
    import json

    return json.dumps(payload, ensure_ascii=False, indent=2)
