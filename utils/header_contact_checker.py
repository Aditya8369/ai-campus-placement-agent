"""
Header Contact & Profile Link Checker (#1794)
=============================================
Locally checks the resume header area for presence and syntax of:
  - Email address
  - Phone number
  - LinkedIn profile URL
  - GitHub profile URL

Privacy & Safety Guarantees:
  - Runs 100% locally with zero outbound network calls.
  - Never logs resume text, email addresses, phone numbers, or profile URLs.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple


_SECTION_BOUNDARY_RE = re.compile(
    r"^\s*[#*_\-]*\s*(?:experience|work\s+experience|employment|internships?|education|academics|projects|skills|technical\s+skills|certifications|summary|objective|profile)\b[:\s]*$",
    re.IGNORECASE,
)

_EMAIL_VALID_RE = re.compile(
    r"^(?!.*\.\.)[A-Za-z0-9](?:[A-Za-z0-9._%+\-]*[A-Za-z0-9])?@[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]*[A-Za-z0-9])?)*\.[A-Za-z]{2,}$"
)
_EMAIL_LABELED_RE = re.compile(r"\b(?:e-?mail|mail)\s*[:\-]\s*([^\s|,;]+)", re.IGNORECASE)
_AT_TOKEN_RE = re.compile(r"[^\s|,;<>()\[\]\"']*@[^\s|,;<>()\[\]\"']*")

_PHONE_LABELED_RE = re.compile(
    r"\b(?:phone|mobile|mob|tel|telephone|contact(?:\s+no\.?)?|cell)\s*[:\-]\s*([+\d][\w\s().\-/+]*|\S+)",
    re.IGNORECASE,
)
_PHONE_PLUS_RE = re.compile(r"(?<!\S)\+[0-9A-Za-z][0-9A-Za-z().\-\s]{2,20}[0-9A-Za-z]?(?=\s|[|,;]|$)")
_PHONE_SEPARATED_RE = re.compile(r"(?<![/\d])(?:\(?\d{3,5}\)?[\s.\-]+){1,3}\d{3,5}(?![/\d])")
_PHONE_PLAIN_DIGITS_RE = re.compile(r"(?<!\d)\d{7,18}(?!\d)")
_YEAR_RANGE_RE = re.compile(r"^(?:19|20)\d{2}\s*[-–—]\s*(?:19|20)\d{2}$")

_GITHUB_USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$")
_GITHUB_RESERVED = frozenset({"login", "signup", "settings", "explore", "topics", "features", "pricing", "orgs"})

_LINKEDIN_CANDIDATE_RE = re.compile(
    r"(?:https?://|htp://|ftp://)?(?:www\.)?linked[a-z]*\.(?:com|in|co|org|con)(?:/[^\s|,;<>()\[\]\"']*)?|\blinkedin\s*[:\-]\s*([^\s|,;]+)",
    re.IGNORECASE,
)
_GITHUB_CANDIDATE_RE = re.compile(
    r"(?:https?://|htp://|ftp://)?(?:www\.)?gith[a-z]*\.(?:com|io|org|con)(?:/[^\s|,;<>()\[\]\"']*)?|\bgithub\s*[:\-]\s*([^\s|,;]+)",
    re.IGNORECASE,
)


def extract_header_text(resume_text: str, max_lines: int = 12, max_chars: int = 900) -> str:
    """Extracts the top header block prior to main resume sections."""
    if not resume_text or not isinstance(resume_text, str):
        return ""

    header_lines: List[str] = []
    for raw_line in resume_text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            if len(header_lines) >= max_lines:
                break
            continue
        if header_lines and _SECTION_BOUNDARY_RE.match(stripped):
            break
        header_lines.append(stripped)
        if len(header_lines) >= max_lines:
            break

    return "\n".join(header_lines)[:max_chars]


def _check_email(header: str) -> Dict[str, Any]:
    candidates: List[str] = []
    for m in _EMAIL_LABELED_RE.finditer(header):
        tok = m.group(1).strip(".,;:<>()[]\"'")
        if tok:
            candidates.append(tok)

    for m in _AT_TOKEN_RE.finditer(header):
        tok = m.group(0).strip(".,;:<>()[]\"'")
        if "@" in tok and tok not in candidates:
            candidates.append(tok)

    if not candidates:
        return {
            "field": "email",
            "label": "Email Address",
            "present": False,
            "valid": False,
            "status": "missing",
            "issue": "No email address found in the resume header.",
            "fix": "Add a valid email address in your resume header (e.g., name@domain.com).",
        }

    if any(_EMAIL_VALID_RE.match(c) for c in candidates):
        return {
            "field": "email",
            "label": "Email Address",
            "present": True,
            "valid": True,
            "status": "valid",
            "issue": None,
            "fix": None,
        }

    return {
        "field": "email",
        "label": "Email Address",
        "present": True,
        "valid": False,
        "status": "malformed",
        "issue": "The email address in your resume header appears malformed.",
        "fix": "Fix your header email format to a valid address like name@domain.com.",
    }


def _is_valid_phone_candidate(candidate: str) -> bool:
    clean = candidate.strip()
    if re.search(r"[A-Za-z]", clean):
        return False
    digits = re.sub(r"\D", "", clean)
    return 10 <= len(digits) <= 15


def _check_phone(header: str) -> Dict[str, Any]:
    # Strip URLs and emails so numeric handles/dates in links do not look like phones
    sanitized = re.sub(r"https?://\S+", " ", header)
    sanitized = _AT_TOKEN_RE.sub(" ", sanitized)

    candidates: List[str] = []
    for m in _PHONE_LABELED_RE.finditer(sanitized):
        raw_val = re.split(r"[|,;\n]", m.group(1))[0].strip()
        if raw_val:
            candidates.append(raw_val)

    for m in _PHONE_PLUS_RE.finditer(sanitized):
        val = m.group(0).strip()
        if val not in candidates:
            candidates.append(val)

    for m in _PHONE_SEPARATED_RE.finditer(sanitized):
        val = m.group(0).strip()
        if _YEAR_RANGE_RE.match(val):
            continue
        digits = re.sub(r"\D", "", val)
        if len(digits) >= 7 and val not in candidates:
            candidates.append(val)

    for m in _PHONE_PLAIN_DIGITS_RE.finditer(sanitized):
        val = m.group(0).strip()
        if val not in candidates:
            candidates.append(val)

    if not candidates:
        return {
            "field": "phone",
            "label": "Phone Number",
            "present": False,
            "valid": False,
            "status": "missing",
            "issue": "No phone number found in the resume header.",
            "fix": "Add a reachable 10-to-15 digit phone number (with country code) in your header.",
        }

    if any(_is_valid_phone_candidate(c) for c in candidates):
        return {
            "field": "phone",
            "label": "Phone Number",
            "present": True,
            "valid": True,
            "status": "valid",
            "issue": None,
            "fix": None,
        }

    return {
        "field": "phone",
        "label": "Phone Number",
        "present": True,
        "valid": False,
        "status": "malformed",
        "issue": "The phone number in your resume header appears incomplete or malformed.",
        "fix": "Use a valid 10-to-15 digit phone number without extra letters or missing digits.",
    }


def _normalize_for_url_parse(raw_candidate: str) -> Tuple[str, Optional[urllib.parse.ParseResult]]:
    cleaned = raw_candidate.strip().rstrip(".,;:!?)'\"]>")
    if "://" in cleaned:
        scheme = cleaned.split("://", 1)[0].lower()
        if scheme not in ("http", "https"):
            return cleaned, None
        target = cleaned
    else:
        target = f"https://{cleaned}"
    try:
        parsed = urllib.parse.urlparse(target)
        return cleaned, parsed
    except Exception:
        return cleaned, None


def _check_linkedin(header: str) -> Dict[str, Any]:
    candidates: List[str] = []
    for m in _LINKEDIN_CANDIDATE_RE.finditer(header):
        tok = (m.group(1) or m.group(0)).strip(".,;:<>()[]\"'")
        if tok and tok not in candidates:
            candidates.append(tok)

    if not candidates:
        return {
            "field": "linkedin",
            "label": "LinkedIn URL",
            "present": False,
            "valid": False,
            "status": "missing",
            "issue": "No LinkedIn profile URL found in the resume header.",
            "fix": "Add your LinkedIn profile URL (https://www.linkedin.com/in/<username>) to the header.",
        }

    for cand in candidates:
        _, parsed = _normalize_for_url_parse(cand)
        if not parsed:
            continue
        host = (parsed.hostname or "").lower()
        path_parts = [p for p in (parsed.path or "").split("/") if p]
        if host in ("linkedin.com", "www.linkedin.com") and len(path_parts) >= 2 and path_parts[0] in ("in", "pub"):
            handle = path_parts[1]
            if re.match(r"^[A-Za-z0-9\-_%]{2,100}$", handle):
                return {
                    "field": "linkedin",
                    "label": "LinkedIn URL",
                    "present": True,
                    "valid": True,
                    "status": "valid",
                    "issue": None,
                    "fix": None,
                }

    return {
        "field": "linkedin",
        "label": "LinkedIn URL",
        "present": True,
        "valid": False,
        "status": "malformed",
        "issue": "The LinkedIn link in your resume header is malformed or missing '/in/<username>'.",
        "fix": "Use a valid LinkedIn profile URL such as https://www.linkedin.com/in/<username>.",
    }


def _check_github(header: str) -> Dict[str, Any]:
    candidates: List[str] = []
    for m in _GITHUB_CANDIDATE_RE.finditer(header):
        tok = (m.group(1) or m.group(0)).strip(".,;:<>()[]\"'")
        if tok and tok not in candidates:
            candidates.append(tok)

    if not candidates:
        return {
            "field": "github",
            "label": "GitHub URL",
            "present": False,
            "valid": False,
            "status": "missing",
            "issue": "No GitHub profile URL found in the resume header.",
            "fix": "Add your GitHub profile URL (https://github.com/<username>) to the header.",
        }

    for cand in candidates:
        _, parsed = _normalize_for_url_parse(cand)
        if not parsed:
            continue
        host = (parsed.hostname or "").lower()
        path_parts = [p for p in (parsed.path or "").split("/") if p]
        if host in ("github.com", "www.github.com") and len(path_parts) >= 1:
            username = path_parts[0]
            if username.lower() not in _GITHUB_RESERVED and _GITHUB_USERNAME_RE.match(username):
                return {
                    "field": "github",
                    "label": "GitHub URL",
                    "present": True,
                    "valid": True,
                    "status": "valid",
                    "issue": None,
                    "fix": None,
                }

    return {
        "field": "github",
        "label": "GitHub URL",
        "present": True,
        "valid": False,
        "status": "malformed",
        "issue": "The GitHub link in your resume header is malformed or missing a username.",
        "fix": "Use a valid GitHub profile URL such as https://github.com/<username>.",
    }


def check_header_contacts(resume_text: str) -> Dict[str, Any]:
    """
    Locally checks the resume header for email, phone, LinkedIn, and GitHub URLs.
    Returns missing/malformed items with short fixes; never logs personal data.
    """
    header = extract_header_text(resume_text)
    checks = {
        "email": _check_email(header),
        "phone": _check_phone(header),
        "linkedin": _check_linkedin(header),
        "github": _check_github(header),
    }

    missing_items = [c for c in checks.values() if c["status"] == "missing"]
    malformed_items = [c for c in checks.values() if c["status"] == "malformed"]
    issues = malformed_items + missing_items
    all_valid = len(issues) == 0

    if all_valid:
        summary = "All header contact details and profile links (email, phone, LinkedIn, GitHub) are present and well formed."
    else:
        summary = (
            f"Header check found {len(malformed_items)} malformed and "
            f"{len(missing_items)} missing contact/profile item(s)."
        )

    return {
        "has_issues": not all_valid,
        "all_valid": all_valid,
        "checks": checks,
        "missing_items": missing_items,
        "malformed_items": malformed_items,
        "issues": issues,
        "local_only": True,
        "network_calls_made": 0,
        "logs_personal_data": False,
        "summary": summary,
    }
