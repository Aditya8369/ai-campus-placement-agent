"""
Resume PII Detection & Redaction Utility (#295)
==============================================
Detects and redacts personal contact details and Personally Identifiable
Information (PII) from candidate resumes before the prompt is constructed
and sent to external AI model endpoints (Gemini API).

Guarantees candidate privacy by replacing:
- Email addresses -> [EMAIL]
- Domestic & International phone numbers (including Indian formats) -> [PHONE]
- Physical / Street address lines and Postal / PIN codes -> [ADDRESS]
- Personal web links / social profiles -> [LINK]

Maintains document structure, ATS scoring integrity, and section classification.
Original resume text is preserved in the user's local stored records.
Redaction is enabled by default and can be toggled via `config.ENABLE_PII_REDACTION`.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Standard redaction placeholder tokens (#295)
PLACEHOLDER_EMAIL = "[EMAIL]"
PLACEHOLDER_PHONE = "[PHONE]"
PLACEHOLDER_ADDRESS = "[ADDRESS]"
PLACEHOLDER_LINK = "[LINK]"

REDACTION_PLACEHOLDERS = {
    "email": PLACEHOLDER_EMAIL,
    "phone": PLACEHOLDER_PHONE,
    "address": PLACEHOLDER_ADDRESS,
    "link": PLACEHOLDER_LINK,
}

# Regex pattern for email detection (RFC-compliant)
EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# International phone numbers with leading '+' or '00' dialing prefix
# Covers E.164 compact (+447911123456, +8613800138000), trunk (0) (+44 (0) 20 7946 0958),
# and grouped national/international subscriber blocks (+49 30 12345678, +65 91234567, 0044 20 7946 0958)
INTL_PHONE_PATTERN = re.compile(
    r"(?:\+|(?<![\dA-Za-z])00)\d{1,3}(?:[ \t.-]?\(?\d{1,11}\)?){1,6}\b"
)

# Trunk-prefixed domestic/UK landlines & mobiles (e.g., 020 7946 0958, 07911 123456)
TRUNK_PHONE_PATTERN = re.compile(
    r"\b0\d{2,4}[ \t.-]\d{3,4}(?:[ \t.-]?\d{3,4})?\b"
)

# Indian mobile phone formats:
# 10 digits starting with [6-9], with optional +91, 91, or 0 prefix and optional delimiters
INDIAN_PHONE_PATTERN = re.compile(
    r"(?:(?:\+91|91|0)[ \t.-]?)?(?:\([6-9]\d{2}\)|[6-9]\d{2})[ \t.-]?\d{3}[ \t.-]?\d{4}\b"
    r"|(?:(?:\+91|91|0)[ \t.-]?)?[6-9]\d{4}[ \t.-]?\d{5}\b"
    r"|(?:(?:\+91|91|0)[ \t.-]?)?[6-9]\d{9}\b"
)

# Indian landline with STD code (e.g., 011-23456789, +91 11 2345 6789)
INDIAN_LANDLINE_PATTERN = re.compile(
    r"(?:(?:\+91|91|0)[ \t.-]?)?\d{2,4}[ \t.-]?\d{6,8}\b"
)

# US / North American domestic phone format
US_PHONE_PATTERN = re.compile(
    r"(?:\(\d{3}\)|\b\d{3}\b)[ \t.-]\d{3}[ \t.-]\d{4}\b"
)

# Explicitly labeled phone numbers (e.g., "Phone: ...", "Mobile: ...")
LABELED_PHONE_PATTERN = re.compile(
    r"(?i)\b(?:phone|tel|telephone|mobile|cell|call|contact|whatsapp)[ \t]*:[ \t]*([+\d \t().-]{7,25})\b"
)

# Address labels (e.g., "Address: ...", "Permanent Address: ...")
ADDRESS_LABEL_PATTERN = re.compile(
    r"(?i)^([ \t]*(?:permanent\s+address|current\s+address|residential\s+address|postal\s+address|mailing\s+address|home\s+address|address)[ \t]*:[ \t]*)(.+)$"
)

# Address keyword indicators
ADDRESS_KEYWORD_PATTERN = re.compile(
    r"(?i)\b(?:street|st\b|road|rd\b|avenue|ave\b|boulevard|blvd\b|lane|ln\b|drive|dr\b|nagar|colony|layout|sector|block|tower|phase|cross|main|society|apartment|apartments|apt\b|flat|plot)\b"
)

# Postal / PIN codes (5-6 digits, optional US ZIP+4, plus UK/Canadian alphanumeric postcodes)
POSTAL_CODE_PATTERN = re.compile(
    r"\b\d{5,6}(?:-\d{4})?\b|\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b|\b[A-Z]\d[A-Z]\s*\d[A-Z]\d\b"
)

# Inline street address pattern supporting shared contact header lines (stops at delimiters/newlines)
INLINE_STREET_ADDRESS_PATTERN = re.compile(
    r"(?i)"
    r"\bP\.?\s*O\.?\s*Box\s+\d+(?:,\s*[A-Za-z0-9\s-]{2,35})?"
    r"|\b\d{1,6}[A-Za-z]?(?:-\d+)?\s+[A-Za-z0-9.\s'-]{2,45}?"
    r"\b(?:Street|St\.?|Road|Rd\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Lane|Ln\.?|Drive|Dr\.?|Terrace|Court|Ct\.?|Way|Place|Pl\.?|Circle|Parkway|Pkwy\.?|Cross|Main|Marg|Nagar|Colony|Sector)\b"
    r"(?:(?:,\s*|\s+)(?:Apt\.?|Suite|Ste\.?|Flat|Unit|#)?[ \tA-Za-z0-9-]{1,28}){0,4}"
    r"(?:(?:,\s*|\s+)(?:[A-Z]{2}\s+\d{5}(?:-\d{4})?|[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}|[A-Z]\d[A-Z]\s*\d[A-Z]\d|\d{5,6}))?"
)

# Pincode / Postal code labeled lines
PINCODE_LINE_PATTERN = re.compile(
    r"(?i)\b(?:pin\s*code|postal\s*code|pincode|zip\s*code|zip)[ \t]*:[ \t]*\d{5,6}(?:-\d{4})?\b"
)

# URLs, websites, and professional profile links
LINK_PATTERN = re.compile(
    r"(?i)\b(?:https?://|www\.)[^\s<>\"]+"
    r"|\b(?:github\.com|linkedin\.com)/[^\s<>\"]+"
)


def _is_valid_phone(candidate: str) -> bool:
    """
    Validates whether a matched candidate string constitutes a genuine phone number.
    Filters out year ranges (e.g., 2019 - 2023), repeated digits, and short numerical strings.
    """
    if not candidate:
        return False
    digits = re.sub(r"\D", "", candidate)
    if not (8 <= len(digits) <= 15):
        return False
    # Exclude 8-digit graduation or employment year ranges like 2019-2023
    if len(digits) == 8 and re.match(r"^(19|20)\d{2}(19|20)\d{2}$", digits):
        return False
    # Exclude repeated single digit e.g. 0000000000 or 1111111111
    if len(set(digits)) <= 1:
        return False
    return True


def find_phone_spans(text: str) -> List[Tuple[int, int, str]]:
    """
    Finds non-overlapping character spans of phone numbers in the text.
    Returns list of (start_idx, end_idx, matched_string) sorted by start position.
    """
    if not text:
        return []

    candidates: List[Tuple[int, int, str]] = []

    # 1. Check labeled phones
    for m in LABELED_PHONE_PATTERN.finditer(text):
        val = m.group(1).strip()
        if _is_valid_phone(val):
            candidates.append((m.start(1), m.end(1), val))

    # 2. Check pattern phones
    for pat in [INTL_PHONE_PATTERN, INDIAN_PHONE_PATTERN, US_PHONE_PATTERN, INDIAN_LANDLINE_PATTERN, TRUNK_PHONE_PATTERN]:
        for m in pat.finditer(text):
            val = m.group().strip()
            if _is_valid_phone(val):
                candidates.append((m.start(), m.end(), val))

    # Sort candidates by start ascending and length descending
    candidates.sort(key=lambda x: (x[0], -(x[1] - x[0])))

    filtered: List[Tuple[int, int, str]] = []
    last_end = 0
    for s, e, val in candidates:
        if s >= last_end:
            filtered.append((s, e, val))
            last_end = e

    return filtered


def detect_pii(text: str) -> Dict[str, Any]:
    """
    Audits resume text and returns detected PII entities and categories without modifying the text.
    """
    if not text or not text.strip():
        return {
            "has_pii": False,
            "emails": [],
            "phones": [],
            "addresses": [],
            "links": [],
            "counts": {"emails": 0, "phones": 0, "addresses": 0, "links": 0},
            "total_count": 0,
        }

    emails = sorted(list(set(EMAIL_PATTERN.findall(text))))

    phone_spans = find_phone_spans(text)
    phones = sorted(list(set(p[2] for p in phone_spans)))

    links = sorted(list(set(m.group() for m in LINK_PATTERN.finditer(text))))

    addresses = []
    for line in text.split("\n"):
        label_match = ADDRESS_LABEL_PATTERN.match(line)
        if label_match:
            addresses.append(label_match.group(2).strip())
            continue
        if PINCODE_LINE_PATTERN.search(line):
            addresses.append(line.strip())
            continue
        inline_matches = [m.group(0).strip() for m in INLINE_STREET_ADDRESS_PATTERN.finditer(line) if m.group(0).strip()]
        if inline_matches:
            addresses.extend(inline_matches)
            continue
        if ADDRESS_KEYWORD_PATTERN.search(line) and POSTAL_CODE_PATTERN.search(line):
            addresses.append(line.strip())

    addresses = sorted(list(set(addresses)))

    counts = {
        "emails": len(emails),
        "phones": len(phones),
        "addresses": len(addresses),
        "links": len(links),
    }
    total_count = sum(counts.values())

    return {
        "has_pii": total_count > 0,
        "emails": emails,
        "phones": phones,
        "addresses": addresses,
        "links": links,
        "counts": counts,
        "total_count": total_count,
    }


def has_pii(text: str) -> bool:
    """Returns True if any PII entity is detected in the text."""
    return detect_pii(text)["has_pii"]


def get_pii_counts(text: str) -> Dict[str, int]:
    """Returns count of detected PII entities grouped by category."""
    return detect_pii(text)["counts"]


def redact_pii(
    text: str,
    enabled: Optional[bool] = None,
    redact_emails: bool = True,
    redact_phones: bool = True,
    redact_addresses: bool = True,
    redact_links: bool = True,
) -> str:
    """
    Sanitizes personal identifiable details from resume text before dispatching to AI.

    Args:
        text: Raw resume text extracted from upload.
        enabled: Optional boolean flag. If None, resolves to config.ENABLE_PII_REDACTION (default: True).
        redact_emails: Whether to replace email addresses with [EMAIL].
        redact_phones: Whether to replace phone numbers with [PHONE].
        redact_addresses: Whether to replace physical address lines with [ADDRESS].
        redact_links: Whether to replace profile / web URLs with [LINK].

    Returns:
        Redacted text safe for model ingestion, or original text if disabled or empty.
    """
    if not text:
        return text

    if enabled is None:
        try:
            import config
            enabled = getattr(config, "ENABLE_PII_REDACTION", True)
        except Exception:
            enabled = True

    if not enabled:
        return text

    result = text

    # 1. Redact Emails
    if redact_emails:
        emails = sorted(set(EMAIL_PATTERN.findall(result)), key=len, reverse=True)
        for email in emails:
            result = result.replace(email, PLACEHOLDER_EMAIL)

    # 2. Redact Links & URLs
    if redact_links:
        link_matches = sorted(set(m.group() for m in LINK_PATTERN.finditer(result)), key=len, reverse=True)
        for link in link_matches:
            result = result.replace(link, PLACEHOLDER_LINK)

    # 3. Redact Phone Numbers (using reverse index replacement)
    if redact_phones:
        phone_spans = find_phone_spans(result)
        for s, e, _ in reversed(phone_spans):
            result = result[:s] + PLACEHOLDER_PHONE + result[e:]

    # 4. Redact Street Addresses & PIN codes
    if redact_addresses:
        lines = result.split("\n")
        redacted_lines = []
        for line in lines:
            # Case A: Explicit address label (e.g. "Address: 123 Main St, Springfield")
            label_match = ADDRESS_LABEL_PATTERN.match(line)
            if label_match:
                prefix = label_match.group(1)
                redacted_lines.append(f"{prefix}{PLACEHOLDER_ADDRESS}")
                continue

            # Case B: Labeled pincode / postal line (e.g. "Pin Code: 560001")
            if PINCODE_LINE_PATTERN.search(line):
                line = PINCODE_LINE_PATTERN.sub(PLACEHOLDER_ADDRESS, line)
                redacted_lines.append(line)
                continue

            # Case B2: Shared contact header lines separated by pipe/bullet (mask only street address segments)
            if ("|" in line or "\u2022" in line) and INLINE_STREET_ADDRESS_PATTERN.search(line):
                redacted_lines.append(INLINE_STREET_ADDRESS_PATTERN.sub(PLACEHOLDER_ADDRESS, line))
                continue

            # Case C: Standalone line with address indicator and postal code
            if ADDRESS_KEYWORD_PATTERN.search(line) and POSTAL_CODE_PATTERN.search(line):
                leading_ws = line[:len(line) - len(line.lstrip())]
                redacted_lines.append(f"{leading_ws}{PLACEHOLDER_ADDRESS}")
                continue

            # Case D: Inline street address or standalone street number + street indicator
            if INLINE_STREET_ADDRESS_PATTERN.search(line):
                redacted_lines.append(INLINE_STREET_ADDRESS_PATTERN.sub(PLACEHOLDER_ADDRESS, line))
                continue

            redacted_lines.append(line)
        result = "\n".join(redacted_lines)

    return result


def is_pii_redaction_enabled() -> bool:
    """Return True when contact-detail masking before third-party prompts is enabled in config."""
    try:
        import config
        return bool(getattr(config, "ENABLE_PII_REDACTION", True))
    except Exception:
        return True


def extract_original_contact_details(analysis_data: Optional[Dict[str, Any]]) -> Dict[str, List[str]]:
    """
    Extract unmasked emails, phone numbers, and street addresses from locally stored
    analysis data (e.g. `results['extracted_resume_text']`) for inclusion in local views and PDF reports (#1507).
    """
    if not isinstance(analysis_data, dict):
        return {"emails": [], "phones": [], "addresses": []}
    results = analysis_data.get("results") or {}
    if isinstance(results, str):
        results = {}
    raw_text = (
        analysis_data.get("resume_text")
        or (results.get("extracted_resume_text") if isinstance(results, dict) else "")
        or (results.get("resume_text") if isinstance(results, dict) else "")
        or ""
    )
    if not raw_text:
        return {"emails": [], "phones": [], "addresses": []}
    detected = detect_pii(raw_text)
    return {
        "emails": list(detected.get("emails") or []),
        "phones": list(detected.get("phones") or []),
        "addresses": list(detected.get("addresses") or []),
    }
