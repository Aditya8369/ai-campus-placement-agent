"""
File Extraction Quality Indicators & Text Diagnostics (utils/extraction_quality_indicator.py)
=============================================================================================
Evaluates the quality and readability of text extracted from uploaded resume files (PDF, DOCX, TXT).
Measures character density, garbled symbol ratios, word structure, section header recognition,
and provides diagnostic scores and actionable warnings (Issue #798).
"""

import re
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Standard resume section headings to evaluate structure recognition
STANDARD_SECTION_PATTERNS = [
    r"\b(?:education|academic|qualifications?)\b",
    r"\b(?:experience|work\s+experience|employment|internships?)\b",
    r"\b(?:skills|technical\s+skills|core\s+competencies|technologies)\b",
    r"\b(?:projects|academic\s+projects|personal\s+projects)\b",
    r"\b(?:certifications?|licenses?|achievements?|awards?)\b",
]


def assess_extraction_quality(extracted_text: str, filename: str = "") -> Dict[str, Any]:
    """
    Performs comprehensive diagnostic inspection on extracted document text:
    1. Word count & character count sufficiency.
    2. Non-ASCII and unprintable garbled symbol ratio.
    3. Average word length distribution (flags run-on words from bad PDF font mapping).
    4. Section header detection rate.
    5. Overall extraction quality score (0 - 100) and recommendation tier.
    """
    if not extracted_text or not extracted_text.strip():
        return {
            "quality_score": 0,
            "quality_tier": "Unreadable",
            "is_usable": False,
            "word_count": 0,
            "char_count": 0,
            "warnings": ["The uploaded file yielded empty or unextractable text. It may be an image-only scan."],
            "recognized_sections": [],
            "metrics": {
                "symbol_ratio": 1.0,
                "avg_word_length": 0,
                "recognized_section_count": 0,
            },
        }

    text = extracted_text.strip()
    char_count = len(text)
    words = text.split()
    word_count = len(words)

    warnings: List[str] = []

    # 1. Length check
    if word_count < 60:
        warnings.append(
            f"Extracted only {word_count} words. The document may be truncated or predominantly graphics."
        )

    # 2. Non-printable / symbol ratio check
    # Count unusual replacement characters, null bytes, or non-ASCII noise
    unusual_chars = len(re.findall(r"[^\x20-\x7E\s\u00A0-\u00FF\u2010-\u2022]", text))
    symbol_ratio = round(unusual_chars / max(1, char_count), 4)

    if symbol_ratio > 0.08:
        warnings.append(
            f"High proportion of unrecognized symbols ({round(symbol_ratio * 100, 1)}%). "
            "Text encoding or font embedding in this PDF may be corrupted."
        )

    # 3. Average word length (run-on text detection)
    avg_word_length = round(sum(len(w) for w in words) / max(1, word_count), 2)
    if avg_word_length > 15.0:
        warnings.append(
            f"Unusually high average word length ({avg_word_length} chars). Words appear merged without spaces."
        )
    elif avg_word_length < 2.5 and word_count > 50:
        warnings.append(
            f"Unusually low average word length ({avg_word_length} chars). Text may be fragmented."
        )

    # 4. Section headers recognition
    recognized_sections = []
    for pattern in STANDARD_SECTION_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            clean_name = match.group(0).capitalize()
            if clean_name not in recognized_sections:
                recognized_sections.append(clean_name)

    section_recognition_rate = len(recognized_sections) / len(STANDARD_SECTION_PATTERNS)
    if section_recognition_rate < 0.4:
        warnings.append(
            "Standard resume headings (Education, Experience, Skills, Projects) were poorly detected."
        )

    # 5. Composite Score Calculation
    base_score = 100

    if word_count < 100:
        base_score -= 30
    elif word_count < 180:
        base_score -= 15

    # Deduct for symbol noise
    base_score -= min(35, int(symbol_ratio * 300))

    # Deduct for word length anomaly
    if avg_word_length > 15.0 or avg_word_length < 2.5:
        base_score -= 20

    # Bonus / deduction for section headers
    if section_recognition_rate >= 0.8:
        base_score += 5
    elif section_recognition_rate < 0.4:
        base_score -= 15

    quality_score = max(5, min(100, base_score))

    if quality_score >= 80:
        tier = "Excellent"
        is_usable = True
    elif quality_score >= 60:
        tier = "Good"
        is_usable = True
    elif quality_score >= 40:
        tier = "Fair / Degraded"
        is_usable = True
    else:
        tier = "Poor / Unusable"
        is_usable = False

    return {
        "filename": filename,
        "quality_score": quality_score,
        "quality_tier": tier,
        "is_usable": is_usable,
        "word_count": word_count,
        "char_count": char_count,
        "warnings": warnings,
        "recognized_sections": recognized_sections,
        "metrics": {
            "symbol_ratio": symbol_ratio,
            "avg_word_length": avg_word_length,
            "recognized_section_count": len(recognized_sections),
            "total_expected_sections": len(STANDARD_SECTION_PATTERNS),
        },
    }
