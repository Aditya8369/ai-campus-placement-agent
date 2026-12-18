"""
Text Sanitizer and Safe Rendering Utility.
=========================================
Provides safe rendering and URL validation for user-generated content across
the platform (notes, comments, feedback, bookmarks, links, etc.):

1. HTML-Like Text Escaping:
   - Ensures all raw HTML tags, scripts, and brackets (e.g. `<script>`, `<div>`, `<email>`)
     are escaped to entity references (`&lt;...&gt;`) before any rendering.

2. Long String & Word Breaking:
   - Prevents layout overflows or hidden content from unbroken character sequences
     (long hashes, continuous tokens, long URLs) while preserving full readability.

3. URL Scheme Validation & Sanitization:
   - Restricts hyperlinks strictly to safe schemes (`http`, `https`, `mailto`).
   - Rejects dangerous schemes (`javascript:`, `data:`, `vbscript:`, `file:`, `blob:`).
   - Sanitizes and escapes URLs for safe attribute interpolation.

4. Safe Notes & Comments Auto-Linking:
   - Scans user notes and comments for safe URLs, wraps them in secure `<a>` tags
     with `target="_blank" rel="noopener noreferrer" class="safe-link"`, and converts
     newlines to `<br>` without ever exposing unescaped user HTML.
"""

from __future__ import annotations

import html
from html.parser import HTMLParser
import re
import urllib.parse
from typing import Dict, List, Optional, Set, Tuple, Union
from markupsafe import Markup, escape

# Allowed URL schemes for safe hyperlinking
ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "mailto"})

# Dangerous schemes explicitly blacklisted for clarity and immediate rejection
DANGEROUS_URL_SCHEMES: frozenset[str] = frozenset(
    {"javascript", "data", "vbscript", "file", "blob", "about"}
)

# Regex matching candidate URLs inside user text
# Matches http://, https://, or mailto:
# Handles non-whitespace, stopping before trailing sentence punctuation
_URL_CANDIDATE_REGEX = re.compile(
    r"""
    \b(https?://[^\s<>"'()]+|mailto:[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Trailing punctuation characters that are typically part of surrounding prose, not the URL
_TRAILING_PUNCTUATION = ".,!?:;)]}\"'"


def is_safe_url(
    url: Optional[str],
    allowed_schemes: Union[Set[str], frozenset[str]] = ALLOWED_URL_SCHEMES,
    allow_relative: bool = True,
) -> bool:
    """
    Validates whether a URL uses an allowed, safe scheme and lacks dangerous payloads.

    Args:
        url: The candidate URL string.
        allowed_schemes: Set of allowed lowercase URL schemes (default: http, https, mailto).
        allow_relative: Whether internal relative paths (e.g. '/dashboard') are accepted.

    Returns:
        True if the URL is safe, False otherwise.
    """
    if not url or not isinstance(url, str):
        return False

    cleaned = url.strip()
    if not cleaned:
        return False

    # Check for disallowed control characters or zero-byte bypasses
    if any(ord(c) < 32 or ord(c) == 127 for c in cleaned):
        return False

    # Allow relative URLs if explicitly requested (must start with single '/')
    if allow_relative:
        if cleaned.startswith("/") and not cleaned.startswith("//") and not cleaned.startswith("/\\"):
            return True

    # Reject protocol-relative URLs (e.g. '//evil.com') unless scheme is explicit
    if cleaned.startswith("//") or cleaned.startswith("\\\\"):
        return False

    try:
        parsed = urllib.parse.urlsplit(cleaned)
    except Exception:
        return False

    scheme = parsed.scheme.lower()
    if not scheme:
        # No scheme present: if relative allowed and valid path
        if allow_relative and cleaned.startswith("/"):
            return True
        return False

    if scheme in DANGEROUS_URL_SCHEMES:
        return False

    if scheme not in allowed_schemes:
        return False

    # For web URLs (http/https), require a valid non-empty network location (host)
    if scheme in {"http", "https"}:
        if not parsed.netloc or not parsed.netloc.strip():
            return False

    # For mailto:, require a valid email format
    if scheme == "mailto":
        recipient = parsed.path.strip()
        if not recipient or "@" not in recipient:
            return False

    return True


def sanitize_url(
    url: Optional[str],
    default: str = "#",
    allowed_schemes: Union[Set[str], frozenset[str]] = ALLOWED_URL_SCHEMES,
    allow_relative: bool = True,
) -> str:
    """
    Returns the sanitized URL if valid; otherwise returns the safe default fallback.
    The returned URL is properly HTML-attribute escaped.

    Args:
        url: The candidate URL string.
        default: Safe fallback string if invalid (default: '#').
        allowed_schemes: Allowed schemes set.
        allow_relative: Whether to allow relative paths.

    Returns:
        Safe HTML-escaped URL string.
    """
    if is_safe_url(url, allowed_schemes=allowed_schemes, allow_relative=allow_relative):
        assert url is not None
        return html.escape(url.strip(), quote=True)
    return default


def break_long_words(text: Optional[str], max_chunk: int = 60, break_char: str = "\u200B") -> str:
    """
    Inserts a zero-width space into words that exceed `max_chunk` characters without spaces,
    ensuring long continuous character strings can break gracefully without layout overflow.

    Args:
        text: The input text string.
        max_chunk: Maximum characters allowed before a break opportunity.
        break_char: Character to insert (defaults to zero-width space \\u200B).

    Returns:
        String with long unbroken tokens divided.
    """
    if not text:
        return ""

    tokens = text.split(" ")
    broken_tokens = []
    for token in tokens:
        if len(token) > max_chunk and not token.startswith("http://") and not token.startswith("https://"):
            # Chunk the long token
            chunks = [token[i : i + max_chunk] for i in range(0, len(token), max_chunk)]
            broken_tokens.append(break_char.join(chunks))
        else:
            broken_tokens.append(token)

    return " ".join(broken_tokens)


def render_safe_notes(
    text: Optional[str],
    autolink: bool = True,
    max_length: Optional[int] = None,
) -> Markup:
    """
    Renders user notes and comments safely for HTML template insertion:
    1. Escapes all HTML entities so HTML-like text cannot be interpreted as markup.
    2. Autolinks valid HTTP/HTTPS and mailto URLs with `target="_blank" rel="noopener noreferrer"`.
    3. Blocks dangerous schemes (e.g. `javascript:`) from becoming active links.
    4. Converts line breaks (\\r\\n, \\n) into `<br>` tags.
    5. Returns a MarkupSafe `Markup` instance that can be safely embedded in Jinja templates.

    Args:
        text: Raw user notes or comment text.
        autolink: Whether to convert safe URLs to clickable links (default: True).
        max_length: Optional truncation length before rendering.

    Returns:
        MarkupSafe Markup instance containing escaped, safe HTML.
    """
    if text is None:
        return Markup("")

    str_text = str(text)
    if not str_text.strip():
        return Markup("")

    if max_length and len(str_text) > max_length:
        str_text = str_text[:max_length] + "..."

    # Normalize line endings to \n
    normalized = str_text.replace("\r\n", "\n").replace("\r", "\n")

    if not autolink:
        # Just escape HTML and replace newlines with <br>
        escaped = html.escape(normalized, quote=True)
        html_with_br = escaped.replace("\n", "<br>\n")
        return Markup(html_with_br)

    # Process text by segments: find URLs, escape non-URLs, validate and link URLs
    result_pieces = []
    last_idx = 0

    for match in _URL_CANDIDATE_REGEX.finditer(normalized):
        start, end = match.span()

        # Non-URL segment before this match
        if start > last_idx:
            non_url_segment = normalized[last_idx:start]
            result_pieces.append(html.escape(non_url_segment, quote=True))

        raw_url = match.group(1)

        # Strip any trailing sentence punctuation that was captured
        trailing = ""
        while raw_url and raw_url[-1] in _TRAILING_PUNCTUATION:
            trailing = raw_url[-1] + trailing
            raw_url = raw_url[:-1]

        if raw_url and is_safe_url(raw_url):
            escaped_url = html.escape(raw_url, quote=True)
            link_html = (
                f'<a href="{escaped_url}" target="_blank" rel="noopener noreferrer" '
                f'class="safe-link safe-text-break">{escaped_url}</a>'
            )
            result_pieces.append(link_html)
        else:
            # If not a safe URL, render as escaped plain text
            result_pieces.append(html.escape(raw_url, quote=True))

        if trailing:
            result_pieces.append(html.escape(trailing, quote=True))

        last_idx = end

    # Remaining text after the last match
    if last_idx < len(normalized):
        remaining = normalized[last_idx:]
        result_pieces.append(html.escape(remaining, quote=True))

    full_escaped = "".join(result_pieces)
    html_with_br = full_escaped.replace("\n", "<br>\n")
    return Markup(html_with_br)


# ==============================================================================
# HTML Allowlist Cleaner & Safe Markdown Renderer (#2077)
# ==============================================================================

ALLOWED_HTML_TAGS: frozenset[str] = frozenset(
    {
        "p",
        "br",
        "strong",
        "b",
        "em",
        "i",
        "u",
        "s",
        "code",
        "pre",
        "blockquote",
        "ul",
        "ol",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "a",
        "span",
        "mark",
        "hr",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "div",
    }
)

# Tags whose inner content must be completely dropped (never echoed even as text)
DROP_CONTENT_HTML_TAGS: frozenset[str] = frozenset(
    {"script", "style", "iframe", "object", "embed", "svg", "math", "applet", "noscript"}
)

VOID_HTML_TAGS: frozenset[str] = frozenset({"br", "hr"})

ALLOWED_HTML_ATTRIBUTES: Dict[str, frozenset[str]] = {
    "*": frozenset({"class", "aria-label"}),
    "a": frozenset({"href", "title", "target", "rel", "class", "aria-label"}),
    "mark": frozenset({"class", "data-highlight-category", "aria-label"}),
    "span": frozenset({"class", "data-highlight-category", "aria-label"}),
}


class _AllowlistHTMLSanitizer(HTMLParser):
    """Allowlist HTML cleaner restricting tags, attributes, and link schemes (#2077)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._out: List[str] = []
        self._drop_stack: List[str] = []
        self._open_tags: List[str] = []
        self._dropped_anchor_depth: int = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in DROP_CONTENT_HTML_TAGS:
            self._drop_stack.append(tag_lower)
            return
        if self._drop_stack:
            return
        if tag_lower not in ALLOWED_HTML_TAGS:
            return

        if tag_lower == "a":
            href_val: Optional[str] = None
            title_val: Optional[str] = None
            class_val: Optional[str] = None
            aria_val: Optional[str] = None
            for k, v in attrs:
                kl = k.lower()
                if kl.startswith("on"):
                    continue
                if kl == "href" and v is not None:
                    href_val = v
                elif kl == "title" and v is not None:
                    title_val = v
                elif kl == "class" and v is not None:
                    class_val = v
                elif kl == "aria-label" and v is not None:
                    aria_val = v

            if not href_val or not is_safe_url(
                href_val,
                allowed_schemes=ALLOWED_URL_SCHEMES,
                allow_relative=False,
            ):
                # Strip unsafe link while keeping safe visible label text
                self._dropped_anchor_depth += 1
                self._open_tags.append("__dropped_a__")
                return

            attr_parts: List[str] = [f'href="{html.escape(href_val.strip(), quote=True)}"']
            attr_parts.append('target="_blank"')
            attr_parts.append('rel="noopener noreferrer"')
            if title_val:
                attr_parts.append(f'title="{html.escape(title_val.strip(), quote=True)}"')
            if class_val:
                safe_cls = " ".join(re.findall(r"[A-Za-z0-9_-]+", class_val))
                if safe_cls:
                    attr_parts.append(f'class="{safe_cls}"')
            if aria_val:
                attr_parts.append(f'aria-label="{html.escape(aria_val.strip(), quote=True)}"')

            self._out.append(f"<a {' '.join(attr_parts)}>")
            self._open_tags.append("a")
            return

        allowed_for_tag = ALLOWED_HTML_ATTRIBUTES.get(tag_lower, ALLOWED_HTML_ATTRIBUTES["*"])
        clean_attrs: List[str] = []
        for k, v in attrs:
            kl = k.lower()
            if kl.startswith("on") or kl not in allowed_for_tag or v is None:
                continue
            if kl == "class":
                safe_cls = " ".join(re.findall(r"[A-Za-z0-9_-]+", v))
                if safe_cls:
                    clean_attrs.append(f'class="{safe_cls}"')
            else:
                clean_attrs.append(f'{kl}="{html.escape(str(v).strip(), quote=True)}"')

        attr_str = (" " + " ".join(clean_attrs)) if clean_attrs else ""
        if tag_lower in VOID_HTML_TAGS:
            self._out.append(f"<{tag_lower}{attr_str}>")
        else:
            self._out.append(f"<{tag_lower}{attr_str}>")
            self._open_tags.append(tag_lower)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in VOID_HTML_TAGS:
            self.handle_starttag(tag_lower, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if self._drop_stack:
            if tag_lower == self._drop_stack[-1]:
                self._drop_stack.pop()
            elif tag_lower in self._drop_stack:
                while self._drop_stack and self._drop_stack[-1] != tag_lower:
                    self._drop_stack.pop()
                if self._drop_stack:
                    self._drop_stack.pop()
            return

        if tag_lower not in ALLOWED_HTML_TAGS or tag_lower in VOID_HTML_TAGS:
            return

        if tag_lower == "a" and self._open_tags and self._open_tags[-1] == "__dropped_a__":
            self._open_tags.pop()
            self._dropped_anchor_depth = max(0, self._dropped_anchor_depth - 1)
            return

        if tag_lower in self._open_tags:
            while self._open_tags:
                top = self._open_tags.pop()
                if top == "__dropped_a__":
                    self._dropped_anchor_depth = max(0, self._dropped_anchor_depth - 1)
                    continue
                self._out.append(f"</{top}>")
                if top == tag_lower:
                    break

    def handle_data(self, data: str) -> None:
        if self._drop_stack:
            return
        self._out.append(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        # Never preserve raw HTML comments
        return

    def get_clean_html(self) -> Markup:
        while self._open_tags:
            top = self._open_tags.pop()
            if top != "__dropped_a__":
                self._out.append(f"</{top}>")
        return Markup("".join(self._out))


def sanitize_html(raw_html: Optional[str]) -> Markup:
    """
    Cleans HTML with an explicit tag/attribute allowlist, removing scripts,
    inline event handlers (`on*`), unsafe CSS attributes, and restricting
    `<a href>` strictly to `http`, `https`, and `mailto` with `rel="noopener noreferrer"` (#2077).
    """
    if raw_html is None:
        return Markup("")
    text = str(raw_html)
    if not text.strip():
        return Markup("")

    cleaner = _AllowlistHTMLSanitizer()
    cleaner.feed(text)
    cleaner.close()
    return cleaner.get_clean_html()


def _format_markdown_inline(line: str) -> str:
    """Converts inline Markdown syntax while preserving raw tags for allowlist cleaning."""
    code_stash: List[str] = []

    def _stash_code(m: re.Match[str]) -> str:
        code_stash.append(f"<code>{html.escape(m.group(1), quote=True)}</code>")
        return f"\x00MD_CODE_{len(code_stash) - 1}\x00"

    formatted = re.sub(r"`([^`]+)`", _stash_code, line)

    # Convert [label](url) links (including bare-scheme checks before sanitize_html pass)
    def _replace_md_link(m: re.Match[str]) -> str:
        label = m.group(1)
        url = m.group(2).strip()
        if is_safe_url(url, allowed_schemes=ALLOWED_URL_SCHEMES, allow_relative=False):
            return (
                f'<a href="{html.escape(url, quote=True)}" target="_blank" '
                f'rel="noopener noreferrer">{html.escape(label, quote=True)}</a>'
            )
        return html.escape(label, quote=True)

    formatted = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _replace_md_link, formatted)
    formatted = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", formatted)
    formatted = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", formatted)

    for idx, code_html in enumerate(code_stash):
        formatted = formatted.replace(f"\x00MD_CODE_{idx}\x00", code_html)

    return formatted


def render_safe_markdown(markdown_text: Optional[str]) -> Markup:
    """
    Converts Markdown output (from AI or resume echoes) into HTML and cleans it
    through `sanitize_html()` with the strict tag/attribute/scheme allowlist (#2077).
    """
    if markdown_text is None:
        return Markup("")
    raw = str(markdown_text).replace("\r\n", "\n").replace("\r", "\n")
    if not raw.strip():
        return Markup("")

    html_parts: List[str] = []
    in_ul = False
    in_ol = False
    in_code_block = False
    code_lines: List[str] = []

    def _close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            html_parts.append("</ul>")
            in_ul = False
        if in_ol:
            html_parts.append("</ol>")
            in_ol = False

    for line in raw.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            _close_lists()
            if in_code_block:
                html_parts.append(
                    "<pre><code>" + html.escape("\n".join(code_lines), quote=True) + "</code></pre>"
                )
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        if not stripped:
            _close_lists()
            continue

        heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading_match:
            _close_lists()
            level = len(heading_match.group(1))
            html_parts.append(f"<h{level}>{_format_markdown_inline(heading_match.group(2).strip())}</h{level}>")
            continue

        if stripped.startswith("> "):
            _close_lists()
            html_parts.append(f"<blockquote>{_format_markdown_inline(stripped[2:].strip())}</blockquote>")
            continue

        ul_match = re.match(r"^[-*+]\s+(.+)$", stripped)
        if ul_match:
            if in_ol:
                html_parts.append("</ol>")
                in_ol = False
            if not in_ul:
                html_parts.append("<ul>")
                in_ul = True
            html_parts.append(f"<li>{_format_markdown_inline(ul_match.group(1).strip())}</li>")
            continue

        ol_match = re.match(r"^\d+\.\s+(.+)$", stripped)
        if ol_match:
            if in_ul:
                html_parts.append("</ul>")
                in_ul = False
            if not in_ol:
                html_parts.append("<ol>")
                in_ol = True
            html_parts.append(f"<li>{_format_markdown_inline(ol_match.group(1).strip())}</li>")
            continue

        _close_lists()
        html_parts.append(f"<p>{_format_markdown_inline(stripped)}</p>")

    if in_code_block and code_lines:
        html_parts.append(
            "<pre><code>" + html.escape("\n".join(code_lines), quote=True) + "</code></pre>"
        )
    _close_lists()

    converted = "\n".join(html_parts)
    return sanitize_html(converted)
