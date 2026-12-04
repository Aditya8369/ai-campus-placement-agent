"""
Aptitude Formula Sheets & Shortcut References Service (#990)
============================================================
Loads, validates, and safely renders printable Markdown formula sheets stored in
data/formula_sheets/*.md, and resolves sheet links for aptitude practice topics
and low-scoring diagnostic results.
"""

from __future__ import annotations

import html
import os
import re
from typing import Any, Dict, List, Optional, Tuple

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
FORMULA_SHEETS_DIR = os.path.join(DATA_DIR, "formula_sheets")
APTITUDE_QUESTIONS_PATH = os.path.join(DATA_DIR, "aptitude_questions.json")

REQUIRED_FRONTMATTER_KEYS = (
    "slug",
    "topic",
    "category",
    "category_label",
    "title",
)

REQUIRED_SECTIONS = (
    "Core Formulas & Shortcuts",
    "Worked Example",
    "Common Trap to Avoid",
)

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_CACHE: Optional[Tuple[float, List[Dict[str, Any]]]] = None


def topic_to_slug(topic_name: str) -> str:
    """Convert an aptitude topic title into a clean URL slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (topic_name or "").strip().lower())
    return cleaned.strip("-")


def _parse_frontmatter(raw_text: str) -> Tuple[Dict[str, str], str]:
    """Parse key-value YAML-like frontmatter delimited by `---` lines."""
    lines = raw_text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("Formula sheet must start with '---' frontmatter delimiter.")

    end_idx: Optional[int] = None
    meta: Dict[str, str] = {}
    for idx in range(1, len(lines)):
        line = lines[idx].strip()
        if line == "---":
            end_idx = idx
            break
        if not line:
            continue
        if ":" not in line:
            raise ValueError(f"Malformed frontmatter line: '{line}'")
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")

    if end_idx is None:
        raise ValueError("Closing '---' frontmatter delimiter not found.")

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def _extract_sections(markdown_body: str) -> Dict[str, str]:
    """Extract level-2 Markdown (`## Heading`) sections from a formula sheet body."""
    sections: Dict[str, str] = {}
    current_heading: Optional[str] = None
    buffer: List[str] = []

    for line in markdown_body.splitlines():
        match = re.match(r"^##\s+(.+?)\s*$", line)
        if match:
            if current_heading is not None:
                sections[current_heading] = "\n".join(buffer).strip()
            current_heading = match.group(1)
            buffer = []
        elif current_heading is not None:
            buffer.append(line)

    if current_heading is not None:
        sections[current_heading] = "\n".join(buffer).strip()

    return sections


def _render_inline_markdown(text: str) -> str:
    """Escape HTML safely and render basic inline Markdown (`code`, **bold**, *italic*)."""
    escaped = html.escape(text, quote=True)
    # Preserve inline code spans before bold/italic transforms
    code_tokens: List[str] = []

    def _stash_code(match: re.Match[str]) -> str:
        code_tokens.append(f"<code>{match.group(1)}</code>")
        return f"\x00CODE{len(code_tokens) - 1}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(code_tokens):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def render_markdown_to_html(markdown_body: str) -> str:
    """
    Convert structured Markdown formula-sheet content into semantic Bootstrap-friendly HTML.
    All text content is HTML-escaped to prevent script injection.
    """
    lines = markdown_body.splitlines()
    html_parts: List[str] = []
    in_ul = False
    in_ol = False
    in_blockquote = False
    current_section_slug = ""

    def _close_lists() -> None:
        nonlocal in_ul, in_ol, in_blockquote
        if in_ul:
            html_parts.append("</ul>")
            in_ul = False
        if in_ol:
            html_parts.append("</ol>")
            in_ol = False
        if in_blockquote:
            html_parts.append("</blockquote>")
            in_blockquote = False

    for raw_line in lines:
        line = raw_line.rstrip()
        stripped = line.strip()

        if not stripped:
            _close_lists()
            continue

        h2_match = re.match(r"^##\s+(.+)$", stripped)
        if h2_match:
            _close_lists()
            heading_text = h2_match.group(1).strip()
            current_section_slug = topic_to_slug(heading_text)
            if "trap" in current_section_slug:
                badge_cls = "formula-section-heading formula-section-trap"
            elif "example" in current_section_slug:
                badge_cls = "formula-section-heading formula-section-example"
            else:
                badge_cls = "formula-section-heading formula-section-core"
            html_parts.append(
                f'<h2 class="{badge_cls}">{_render_inline_markdown(heading_text)}</h2>'
            )
            continue

        h3_match = re.match(r"^###\s+(.+)$", stripped)
        if h3_match:
            _close_lists()
            html_parts.append(
                f'<h3 class="formula-subheading">{_render_inline_markdown(h3_match.group(1).strip())}</h3>'
            )
            continue

        ul_match = re.match(r"^[-*]\s+(.+)$", stripped)
        if ul_match:
            if in_ol:
                html_parts.append("</ol>")
                in_ol = False
            if in_blockquote:
                html_parts.append("</blockquote>")
                in_blockquote = False
            if not in_ul:
                html_parts.append('<ul class="formula-list">')
                in_ul = True
            html_parts.append(f"<li>{_render_inline_markdown(ul_match.group(1))}</li>")
            continue

        ol_match = re.match(r"^\d+\.\s+(.+)$", stripped)
        if ol_match:
            if in_ul:
                html_parts.append("</ul>")
                in_ul = False
            if in_blockquote:
                html_parts.append("</blockquote>")
                in_blockquote = False
            if not in_ol:
                html_parts.append('<ol class="formula-steps">')
                in_ol = True
            html_parts.append(f"<li>{_render_inline_markdown(ol_match.group(1))}</li>")
            continue

        bq_match = re.match(r"^>\s*(.+)$", stripped)
        if bq_match:
            if in_ul:
                html_parts.append("</ul>")
                in_ul = False
            if in_ol:
                html_parts.append("</ol>")
                in_ol = False
            if not in_blockquote:
                html_parts.append('<blockquote class="formula-callout">')
                in_blockquote = True
            html_parts.append(f"<p>{_render_inline_markdown(bq_match.group(1))}</p>")
            continue

        _close_lists()
        html_parts.append(f'<p class="formula-paragraph">{_render_inline_markdown(stripped)}</p>')

    _close_lists()
    return "\n".join(html_parts)


def parse_formula_sheet_file(file_path: str) -> Dict[str, Any]:
    """Load, validate, and parse a single Markdown formula sheet."""
    with open(file_path, "r", encoding="utf-8") as fh:
        raw = fh.read()

    meta, body = _parse_frontmatter(raw)
    missing_keys = [k for k in REQUIRED_FRONTMATTER_KEYS if not meta.get(k)]
    if missing_keys:
        raise ValueError(
            f"{os.path.basename(file_path)} missing frontmatter keys: {missing_keys}"
        )

    slug = meta["slug"].strip()
    if not _SLUG_RE.match(slug):
        raise ValueError(f"{os.path.basename(file_path)} invalid slug '{slug}'.")

    sections = _extract_sections(body)
    missing_sections = [
        sec for sec in REQUIRED_SECTIONS if not sections.get(sec, "").strip()
    ]
    if missing_sections:
        raise ValueError(
            f"{os.path.basename(file_path)} missing required non-empty sections: {missing_sections}"
        )

    return {
        "slug": slug,
        "topic": meta["topic"].strip(),
        "category": meta["category"].strip(),
        "category_label": meta["category_label"].strip(),
        "title": meta["title"].strip(),
        "url": f"/aptitude/formulas/{slug}",
        "file_path": file_path,
        "markdown_body": body,
        "sections": sections,
        "html_content": render_markdown_to_html(body),
    }


def _directory_mtime(directory: str) -> float:
    """Compute latest modification time across formula sheet directory for caching."""
    if not os.path.isdir(directory):
        return 0.0
    mtimes = [os.path.getmtime(directory)]
    for name in os.listdir(directory):
        if name.endswith(".md"):
            mtimes.append(os.path.getmtime(os.path.join(directory, name)))
    return max(mtimes)


def load_all_formula_sheets(
    directory: str = FORMULA_SHEETS_DIR,
    force_reload: bool = False,
) -> List[Dict[str, Any]]:
    """Load and parse all Markdown formula sheets ordered by category and topic."""
    global _CACHE
    if directory == FORMULA_SHEETS_DIR and not force_reload and _CACHE is not None:
        if _CACHE[0] == _directory_mtime(directory):
            return _CACHE[1]

    if not os.path.isdir(directory):
        return []

    sheets: List[Dict[str, Any]] = []
    for fname in sorted(os.listdir(directory)):
        if not fname.endswith(".md"):
            continue
        sheets.append(parse_formula_sheet_file(os.path.join(directory, fname)))

    sheets.sort(key=lambda s: (s["category"], s["topic"]))
    if directory == FORMULA_SHEETS_DIR:
        _CACHE = (_directory_mtime(directory), sheets)
    return sheets


def get_formula_sheet_by_slug(
    slug: str,
    directory: str = FORMULA_SHEETS_DIR,
) -> Optional[Dict[str, Any]]:
    """Find a parsed formula sheet by its URL slug."""
    target = (slug or "").strip().lower()
    if not target:
        return None
    for sheet in load_all_formula_sheets(directory=directory):
        if sheet["slug"] == target:
            return sheet
    return None


def get_formula_sheet_for_topic(
    topic_name: str,
    directory: str = FORMULA_SHEETS_DIR,
) -> Optional[Dict[str, Any]]:
    """Resolve an aptitude topic name or slug to its formula sheet metadata."""
    if not topic_name:
        return None
    cleaned = topic_name.strip().lower()
    target_slug = topic_to_slug(topic_name)

    for sheet in load_all_formula_sheets(directory=directory):
        if sheet["topic"].lower() == cleaned or sheet["slug"] == target_slug:
            return sheet
    return None


def get_formula_sheets_by_category(
    directory: str = FORMULA_SHEETS_DIR,
) -> Dict[str, List[Dict[str, Any]]]:
    """Group formula sheets by category key in stable order."""
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for sheet in load_all_formula_sheets(directory=directory):
        grouped.setdefault(sheet["category"], []).append(sheet)
    return grouped


def validate_all_formula_sheets(
    directory: str = FORMULA_SHEETS_DIR,
    questions_path: str = APTITUDE_QUESTIONS_PATH,
) -> Dict[str, Any]:
    """
    Validate all Markdown formula sheet files and confirm 100% coverage of every
    topic present in the aptitude question bank.
    """
    import json

    errors: List[str] = []
    seen_slugs = set()
    seen_topics = set()
    parsed_sheets: List[Dict[str, Any]] = []

    if not os.path.isdir(directory):
        return {
            "valid": False,
            "sheet_count": 0,
            "errors": [f"Formula sheets directory missing: {directory}"],
        }

    md_files = sorted(f for f in os.listdir(directory) if f.endswith(".md"))
    if not md_files:
        errors.append("No Markdown formula sheet files found.")

    for fname in md_files:
        fpath = os.path.join(directory, fname)
        try:
            sheet = parse_formula_sheet_file(fpath)
        except Exception as exc:
            errors.append(f"{fname}: {exc}")
            continue

        expected_fname = f"{sheet['slug']}.md"
        if fname != expected_fname:
            errors.append(f"{fname}: filename must match slug '{expected_fname}'.")

        if sheet["slug"] in seen_slugs:
            errors.append(f"Duplicate slug '{sheet['slug']}' in {fname}.")
        seen_slugs.add(sheet["slug"])

        t_key = sheet["topic"].lower()
        if t_key in seen_topics:
            errors.append(f"Duplicate topic '{sheet['topic']}' in {fname}.")
        seen_topics.add(t_key)
        parsed_sheets.append(sheet)

    # Verify every topic in aptitude_questions.json has a matching formula sheet
    if os.path.exists(questions_path):
        with open(questions_path, "r", encoding="utf-8") as qf:
            questions = json.load(qf)
        bank_topics = sorted({str(q.get("topic", "")).strip() for q in questions if q.get("topic")})
        for topic_name in bank_topics:
            if topic_name.lower() not in seen_topics:
                errors.append(
                    f"Aptitude topic '{topic_name}' in aptitude_questions.json has no matching formula sheet."
                )
    else:
        errors.append(f"Aptitude questions file not found: {questions_path}")

    return {
        "valid": len(errors) == 0,
        "sheet_count": len(parsed_sheets),
        "errors": errors,
    }
