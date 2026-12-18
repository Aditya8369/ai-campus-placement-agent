"""
Overused Template Phrase & Cliché Resume Bullet Detector (#1944).

Compares resume bullets and statement lines against a contributor-editable list
of overused template phrases in ``data/overused_bullet_phrases.json``. Flags
matching lines and suggests adding concrete project details or metrics.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_PHRASES_PATH = Path(__file__).resolve().parents[1] / "data" / "overused_bullet_phrases.json"

_BULLET_PREFIX_RE = re.compile(
    r"^\s*(?:[\u2022\u25cf\u25cb\u25aa\u00b7\-\*\u2013\u2014]+|\d+[.)])\s+"
)
_HEADING_LIKE_RE = re.compile(
    r"^\s*(?:education|experience|projects?|skills?|summary|objective|certifications?|achievements?|declaration|references?)\s*:?\s*$",
    re.IGNORECASE,
)


class TemplatePhraseDataError(ValueError):
    """Raised when the curated template-phrases JSON file is invalid."""


def load_overused_bullet_phrases(data_path: Optional[Path] = None) -> List[Dict[str, str]]:
    """Load curated overused resume phrases from JSON."""
    target = Path(data_path) if data_path else DEFAULT_PHRASES_PATH
    if not target.exists():
        raise TemplatePhraseDataError(f"Overused phrase data file not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TemplatePhraseDataError(f"Invalid JSON in {target}: {exc}") from exc

    raw_phrases = payload.get("phrases") if isinstance(payload, dict) else None
    if not isinstance(raw_phrases, list):
        raise TemplatePhraseDataError("Curated data file must contain a 'phrases' list.")

    cleaned: List[Dict[str, str]] = []
    for entry in raw_phrases:
        if not isinstance(entry, dict):
            continue
        phrase = str(entry.get("phrase") or "").strip()
        if not phrase:
            continue
        cleaned.append(
            {
                "id": str(entry.get("id") or phrase.lower().replace(" ", "-")),
                "phrase": phrase,
                "category": str(entry.get("category") or "template_cliche"),
                "suggestion": str(
                    entry.get("suggestion")
                    or "Replace this template phrase with a project-specific technical detail and measurable outcome."
                ),
            }
        )
    return cleaned


def _compile_phrase_pattern(phrase: str) -> re.Pattern:
    """Build case-insensitive regex tolerant of whitespace/hyphen variations."""
    tokens = [re.escape(tok) for tok in re.split(r"[\s-]+", phrase.strip()) if tok]
    joined = r"[\s-]+".join(tokens)
    return re.compile(rf"(?<!\w){joined}(?!\w)", re.IGNORECASE)


def extract_resume_bullets(resume_text: str) -> List[Dict[str, Any]]:
    """Extract resume bullets (or statement lines if PDF bullets were stripped)."""
    if not resume_text or not resume_text.strip():
        return []

    candidates: List[Dict[str, Any]] = []
    for line_idx, raw_line in enumerate(resume_text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or _HEADING_LIKE_RE.match(stripped):
            continue

        has_marker = bool(_BULLET_PREFIX_RE.match(stripped))
        clean_text = _BULLET_PREFIX_RE.sub("", stripped).strip()
        if len(clean_text.split()) < 3:
            continue

        candidates.append(
            {
                "line_number": line_idx,
                "bullet_text": clean_text,
                "has_bullet_marker": has_marker,
            }
        )
    return candidates


def detect_overused_template_bullets(
    resume_text: str,
    *,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Scan resume bullets against the curated list of overused template phrases."""
    entries = load_overused_bullet_phrases(data_path=data_path)
    compiled = [(entry, _compile_phrase_pattern(entry["phrase"])) for entry in entries]
    bullets = extract_resume_bullets(resume_text)

    findings: List[Dict[str, Any]] = []
    for bullet in bullets:
        line_text = bullet["bullet_text"]
        matched_entries = [entry for entry, rx in compiled if rx.search(line_text)]
        if not matched_entries:
            continue

        primary = matched_entries[0]
        matched_phrases = [m["phrase"] for m in matched_entries]
        findings.append(
            {
                "line_number": bullet["line_number"],
                "bullet_text": line_text,
                "matched_phrase": primary["phrase"],
                "matched_phrases": matched_phrases,
                "category": primary["category"],
                "suggestion": primary["suggestion"],
            }
        )

    flagged_count = len(findings)
    if flagged_count > 0:
        bullet_word = "bullet" if flagged_count == 1 else "bullets"
        summary_message = (
            f"Flagged {flagged_count} {bullet_word} containing overused template phrases. "
            "Replace generic phrasing with project-specific details, tools, or metrics."
        )
    else:
        summary_message = ""

    return {
        "has_flags": flagged_count > 0,
        "flagged_count": flagged_count,
        "total_bullets_checked": len(bullets),
        "phrases_loaded_count": len(entries),
        "findings": findings,
        "summary_message": summary_message,
        "advisory_only": True,
    }
