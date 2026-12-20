"""
Static PDF Hyperlink Annotation vs. Plain-Text URL Auditor (#1242)
==================================================================
Inspects uploaded PDF resumes purely locally (ZERO outbound network requests):
1. Extracts clickable PDF `/Link` annotations (`/Annots` -> `/A` -> `/URI`).
2. Extracts URL-like strings from the extracted PDF page text (filtering out
   emails and code/file names such as `Node.js` or `resume.pdf`).
3. Reports:
   - Plain-text URLs lacking clickable PDF link annotations (with suggestion to make them clickable)
   - Links with malformed domains or syntax
   - Missing GitHub or LinkedIn links for technical roles
"""

from __future__ import annotations

import base64
import io
import os
import re
import urllib.parse
import zlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple, Union

PdfReader = None


def _get_pdf_reader_class():
    if PdfReader is not None:
        return PdfReader
    try:
        from PyPDF2 import PdfReader as _PdfReader  # type: ignore

        return _PdfReader
    except ImportError:
        return None


def __getattr__(name: str) -> Any:
    if name == "HAS_PYPDF2":
        return _get_pdf_reader_class() is not None
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

# Non-URL extensions frequently found in technical resumes (`React.js`, `resume.pdf`, `config.yaml`)
_NON_URL_SUFFIXES: Set[str] = {
    "js", "jsx", "ts", "tsx", "py", "java", "cpp", "cc", "c", "h", "hpp",
    "cs", "go", "rs", "rb", "php", "sh", "sql", "json", "yaml", "yml",
    "xml", "html", "css", "scss", "md", "txt", "csv", "pdf", "docx", "doc",
    "png", "jpg", "jpeg", "gif", "svg", "webp", "zip", "tar", "gz", "env",
}

_TRAILING_PUNCT = ".,;:!?)'\"}]>/"

_TEXT_URL_REGEX = re.compile(
    r"""(?xi)
    (?<![A-Za-z0-9_.+-]@)
    (?:
        (?:[a-z][a-z0-9+.-]{1,12}://[^\s<>"'{}|\\^`]+)
        |
        (?:www\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^\s<>"'{}|\\^`]*)?)
        |
        (?:(?:github\.com|linkedin\.com|gitlab\.com|bitbucket\.org|leetcode\.com|hackerrank\.com|kaggle\.com|medium\.com|dev\.to)(?:/[^\s<>"'{}|\\^`]*)?)
        |
        (?:[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:dev|io|ai|me|app|tech|codes|org|com|net|edu)(?:/[^\s<>"'{}|\\^`]*)?)
    )
    """
)

_NON_TECH_ROLE_KEYWORDS = (
    "human resources",
    "hr ",
    "recruiter",
    "talent acquisition",
    "sales",
    "marketing",
    "business development",
    "operations coordinator",
    "customer support",
    "finance",
    "accounting",
    "content writer",
)

_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_TLD_RE = re.compile(r"^[a-z]{2,24}$")


def is_technical_target_role(target_role: Optional[str]) -> bool:
    """Return True for engineering/technical campus roles (default True when unspecified)."""
    clean = f" {str(target_role or '').strip().lower()} "
    if not clean.strip():
        return True
    return not any(kw in clean for kw in _NON_TECH_ROLE_KEYWORDS)


def _read_pdf_bytes(file_input: Union[str, bytes, bytearray, io.BytesIO, Path]) -> Optional[bytes]:
    if isinstance(file_input, (bytes, bytearray)):
        return bytes(file_input)
    if isinstance(file_input, (str, Path)):
        s_path = str(file_input)
        if os.path.exists(s_path):
            with open(s_path, "rb") as fh:
                return fh.read()
        return None
    if hasattr(file_input, "read"):
        pos = file_input.tell() if hasattr(file_input, "tell") else None
        raw = file_input.read()
        if pos is not None and hasattr(file_input, "seek"):
            file_input.seek(pos)
        return raw if isinstance(raw, bytes) else None
    return None


def _decode_pdf_bytes_fallback(raw_pdf: bytes) -> Tuple[List[str], str]:
    """
    Lightweight pure-Python PDF `/URI` annotation and content-stream text extractor
    used only when `PyPDF2` is unavailable in the runtime environment.
    """
    uris: List[str] = []
    for m in re.finditer(rb"/URI\s*\(([^)]+)\)", raw_pdf):
        uri = m.group(1).decode("latin-1", errors="ignore").strip()
        if uri:
            uris.append(uri)
    for m in re.finditer(rb"/URI\s*<([0-9A-Fa-f]+)>", raw_pdf):
        try:
            raw_hex = bytes.fromhex(m.group(1).decode("ascii"))
            uri = raw_hex.decode("utf-16-be" if raw_hex.startswith(b"\xfe\xff") else "latin-1", errors="ignore").strip()
            if uri:
                uris.append(uri)
        except Exception:
            pass

    text_chunks: List[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", raw_pdf, re.S):
        stream_data = m.group(1).strip()
        decoded_stream: Optional[bytes] = None
        for decoder in (
            lambda b: zlib.decompress(base64.a85decode(b, adobe=True)),
            lambda b: base64.a85decode(b, adobe=True),
            lambda b: zlib.decompress(b),
            lambda b: b,
        ):
            try:
                decoded_stream = decoder(stream_data)
                break
            except Exception:
                continue
        if decoded_stream is None:
            continue
        decoded = decoded_stream.decode("latin-1", errors="ignore")
        for lit in re.findall(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)", decoded):
            cleaned = lit.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            if cleaned.strip():
                text_chunks.append(cleaned)

    return uris, " ".join(text_chunks)


def extract_pdf_annotations_and_text(
    pdf_input: Union[str, bytes, bytearray, io.BytesIO, Path],
    extracted_text: Optional[str] = None,
) -> Tuple[List[str], str]:
    """
    Extract all `/Link` annotation URIs and visible text from a PDF without any network access.
    Prefers `PyPDF2.PdfReader` when available, falling back cleanly to pure-Python parsing.
    """
    raw_bytes = _read_pdf_bytes(pdf_input)
    if not raw_bytes:
        return [], str(extracted_text or "")

    annotations: List[str] = []
    text_parts: List[str] = []

    pdf_reader_cls = _get_pdf_reader_class()
    if pdf_reader_cls is not None:
        try:
            reader = pdf_reader_cls(io.BytesIO(raw_bytes))
            for page in reader.pages:
                if extracted_text is None:
                    try:
                        text_parts.append(page.extract_text() or "")
                    except Exception:
                        pass
                annots = page.get("/Annots") or []
                if hasattr(annots, "get_object"):
                    annots = annots.get_object()
                if not isinstance(annots, (list, tuple)):
                    continue
                for annot_ref in annots:
                    try:
                        annot = annot_ref.get_object() if hasattr(annot_ref, "get_object") else annot_ref
                        if not isinstance(annot, dict):
                            continue
                        if str(annot.get("/Subtype")) != "/Link":
                            continue
                        action = annot.get("/A")
                        if hasattr(action, "get_object"):
                            action = action.get_object()
                        if isinstance(action, dict) and action.get("/URI"):
                            uri_val = str(action.get("/URI")).strip()
                            if uri_val:
                                annotations.append(uri_val)
                    except Exception:
                        continue
            final_text = str(extracted_text) if extracted_text is not None else "\n".join(text_parts)
            return annotations, final_text
        except Exception:
            pass

    fallback_uris, fallback_text = _decode_pdf_bytes_fallback(raw_bytes)
    final_text = str(extracted_text) if extracted_text is not None else fallback_text
    return fallback_uris, final_text


def _strip_trailing_punct(raw: str) -> str:
    val = str(raw or "").strip()
    while val and val[-1] in _TRAILING_PUNCT:
        val = val[:-1]
    return val


def _canonical_comparison_key(url: str) -> str:
    """Normalize URL string for matching annotation URIs against text-extracted URLs."""
    trimmed = _strip_trailing_punct(url)
    if not re.match(r"^[a-z][a-z0-9+.-]*://", trimmed, re.IGNORECASE):
        trimmed = "https://" + trimmed
    parsed = urllib.parse.urlparse(trimmed)
    host = parsed.netloc.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/")
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{host}{path}{query}".lower()


def validate_domain_and_url_syntax(raw_url: str) -> Tuple[bool, str, Optional[str], Optional[str]]:
    """
    Strictly validate URL scheme, domain labels, and platform path offline (no DNS/HTTP calls).
    Returns `(is_valid, link_type, error_reason, suggestion)`.
    """
    cleaned = _strip_trailing_punct(raw_url)
    if not cleaned:
        return False, "portfolio", "Empty URL.", "Provide a valid full URL."

    has_scheme = bool(re.match(r"^[a-z][a-z0-9+.-]*://", cleaned, re.IGNORECASE))
    candidate = cleaned if has_scheme else f"https://{cleaned}"
    try:
        parsed = urllib.parse.urlparse(candidate)
    except Exception:
        return False, "malformed", "Malformed URL syntax.", "Use a standard URL format like https://github.com/username."

    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        return (
            False,
            "malformed",
            f"Unsupported URL scheme '{scheme}'.",
            f"Replace '{scheme}://' with 'https://'.",
        )

    host = parsed.netloc.lower().split(":")[0]
    if not host or "." not in host or ".." in host:
        return (
            False,
            "malformed",
            f"Malformed domain name '{host or cleaned}'.",
            "Include a valid full domain (for example https://github.com/username).",
        )

    labels = host.split(".")
    if any(not _HOST_LABEL_RE.match(lbl) for lbl in labels) or not _TLD_RE.match(labels[-1]):
        return (
            False,
            "malformed",
            f"Malformed domain '{host}'.",
            f"Check the domain spelling in '{cleaned}'.",
        )

    base_host = host[4:] if host.startswith("www.") else host
    path_segments = [seg for seg in parsed.path.strip("/").split("/") if seg]

    if base_host == "github.com":
        if not path_segments or not re.match(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?$", path_segments[0]):
            return (
                False,
                "github",
                "GitHub link is missing a valid username.",
                "Use your full profile URL: https://github.com/<username>.",
            )
        return True, "github", None, None

    if base_host == "linkedin.com":
        if len(path_segments) < 2 or path_segments[0] != "in":
            return (
                False,
                "linkedin",
                "LinkedIn URL should point to a profile path (/in/<handle>).",
                "Use your public LinkedIn profile URL: https://linkedin.com/in/<your-handle>.",
            )
        return True, "linkedin", None, None

    if base_host in ("gitlab.com", "bitbucket.org", "leetcode.com", "hackerrank.com"):
        if not path_segments:
            return (
                False,
                base_host.split(".")[0],
                f"{base_host} link is missing a profile path.",
                f"Include your username in {cleaned}.",
            )
        return True, base_host.split(".")[0], None, None

    return True, "portfolio", None, None


def extract_url_like_text(text: str) -> List[str]:
    """Extract URL-like tokens from text while ignoring emails and filenames (`React.js`, `resume.pdf`)."""
    if not text or not isinstance(text, str):
        return []

    found: List[str] = []
    seen_keys: Set[str] = set()

    for match in _TEXT_URL_REGEX.finditer(text):
        start_idx = match.start()
        if start_idx > 0 and text[start_idx - 1] == "@":
            continue
        raw = _strip_trailing_punct(match.group(0))
        if not raw:
            continue

        # Ignore email domains matched right after '@' or filenames without scheme
        if "@" in raw:
            continue
        if not re.match(r"^(?:https?://|www\.)", raw, re.IGNORECASE) and "/" not in raw:
            ext = raw.rsplit(".", 1)[-1].lower()
            if ext in _NON_URL_SUFFIXES:
                continue

        key = _canonical_comparison_key(raw)
        if key not in seen_keys:
            seen_keys.add(key)
            found.append(raw)

    return found


def audit_pdf_resume_links(
    pdf_input: Union[str, bytes, bytearray, io.BytesIO, Path],
    *,
    extracted_text: Optional[str] = None,
    target_role: Optional[str] = None,
    is_technical_role: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    Compare PDF `/Link` annotations against URL-like text in the PDF without any network calls.
    Flags:
    - Plain-text URLs with no clickable hyperlink annotation
    - Links (annotation or plain text) with malformed domains/syntax
    - Missing GitHub or LinkedIn links for technical roles
    """
    tech_role = is_technical_target_role(target_role) if is_technical_role is None else bool(is_technical_role)
    raw_annots, raw_text = extract_pdf_annotations_and_text(pdf_input, extracted_text=extracted_text)

    # Deduplicate annotation URIs (ignore mailto:/tel:)
    annot_map: Dict[str, str] = {}
    for uri in raw_annots:
        low = uri.strip().lower()
        if low.startswith(("mailto:", "tel:", "#")):
            continue
        key = _canonical_comparison_key(uri)
        if key not in annot_map:
            annot_map[key] = _strip_trailing_punct(uri)

    text_urls = extract_url_like_text(raw_text)

    clickable_links: List[Dict[str, Any]] = []
    plain_text_links: List[Dict[str, Any]] = []
    malformed_links: List[Dict[str, Any]] = []
    detected_types: Set[str] = set()

    # 1. Inspect annotation URIs
    for key, uri in annot_map.items():
        is_valid, link_type, err_reason, suggestion = validate_domain_and_url_syntax(uri)
        if is_valid:
            detected_types.add(link_type)
            clickable_links.append(
                {
                    "url": uri,
                    "link_type": link_type,
                    "is_clickable": True,
                }
            )
        else:
            malformed_links.append(
                {
                    "url": uri,
                    "source": "annotation",
                    "link_type": link_type,
                    "reason": err_reason,
                    "suggestion": suggestion,
                }
            )

    # 2. Inspect URL-like text and check whether backed by a real PDF annotation
    for txt_url in text_urls:
        key = _canonical_comparison_key(txt_url)
        if key in annot_map:
            continue
        is_valid, link_type, err_reason, suggestion = validate_domain_and_url_syntax(txt_url)
        if not is_valid:
            malformed_links.append(
                {
                    "url": txt_url,
                    "source": "plain_text",
                    "link_type": link_type,
                    "reason": err_reason,
                    "suggestion": suggestion,
                }
            )
        else:
            detected_types.add(link_type)
            plain_text_links.append(
                {
                    "url": txt_url,
                    "link_type": link_type,
                    "is_clickable": False,
                    "suggestion": (
                        f"Make '{txt_url}' a clickable hyperlink before exporting to PDF so recruiters can open it directly."
                    ),
                }
            )

    has_github = "github" in detected_types
    has_linkedin = "linkedin" in detected_types
    missing_github = tech_role and not has_github
    missing_linkedin = tech_role and not has_linkedin

    missing_profiles: List[str] = []
    suggestions: List[str] = []
    if plain_text_links:
        suggestions.append(
            f"Convert {len(plain_text_links)} plain-text link(s) into clickable PDF hyperlinks rather than flat text or images."
        )
    if malformed_links:
        suggestions.append(
            f"Fix {len(malformed_links)} link(s) with malformed domains or incomplete profile paths."
        )
    if missing_github:
        missing_profiles.append("GitHub")
        suggestions.append("Add a clickable GitHub profile link (recommended for technical roles).")
    if missing_linkedin:
        missing_profiles.append("LinkedIn")
        suggestions.append("Add a clickable LinkedIn profile link (https://linkedin.com/in/<your-handle>).")

    has_issues = bool(plain_text_links or malformed_links or missing_profiles)
    if not has_issues:
        summary = "All detected resume links have valid domains and clickable PDF hyperlink annotations."
    else:
        parts = []
        if plain_text_links:
            parts.append(f"{len(plain_text_links)} plain-text URL(s) without clickable link annotations")
        if malformed_links:
            parts.append(f"{len(malformed_links)} malformed link(s)")
        if missing_profiles:
            parts.append(f"missing {', '.join(missing_profiles)} profile link(s)")
        summary = "PDF link check found: " + "; ".join(parts) + "."

    return {
        "has_issues": has_issues,
        "has_unlinked_urls": bool(plain_text_links),
        "has_malformed_links": bool(malformed_links),
        "annotation_links": list(annot_map.values()),
        "text_urls": text_urls,
        "clickable_links": clickable_links,
        "plain_text_links": plain_text_links,
        "malformed_links": malformed_links,
        "has_github": has_github,
        "has_linkedin": has_linkedin,
        "missing_github": missing_github,
        "missing_linkedin": missing_linkedin,
        "missing_profiles": missing_profiles,
        "is_technical_role": tech_role,
        "suggestions": suggestions,
        "summary": summary,
        "network_calls_made": 0,
    }
