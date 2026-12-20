"""CSS selector audit and Stylelint parity utilities (#2311).

Parses project stylesheets, collects class and ID references across Jinja
templates, client-side JavaScript modules, and HTML-generating Python modules,
applies `.css-unused-allowlist.json` for dynamic class names, and reports any
selectors that match no template or script alongside CSS structural checks.
"""

from __future__ import annotations

import json
import pathlib
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

_COMMENT_RE = re.compile(r"/\*.*?\*/", flags=re.S)
_CLASS_ATTR_RE = re.compile(r'\bclass\s*=\s*(["\'])(.*?)\1', re.S)
_ID_ATTR_RE = re.compile(r'\bid\s*=\s*(["\'])(.*?)\1', re.S)
_IDENT_RE = re.compile(r"^[A-Za-z_-][A-Za-z0-9_-]*$")
_QUOTED_STR_RE = re.compile(r'(["\'`])((?:\\.|(?!\1).)*)\1')


@dataclass
class UnmatchedSelectorFinding:
    """Represents a CSS selector whose class/ID token was not found statically."""

    file: str
    line: int
    end_line: int
    context: str
    selector: str
    missing_classes: List[str]
    missing_ids: List[str]
    allowlisted: bool
    allowlist_reasons: List[str]

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the finding to a JSON-compatible dictionary."""
        return asdict(self)


def strip_css_comments(css_text: str) -> str:
    """Strip /* ... */ CSS comments while preserving line numbers."""
    return _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), css_text)


def check_css_brace_balance(css_text: str) -> Tuple[int, int]:
    """Return ``(final_depth, negative_excursions)`` after stripping comments/strings."""
    clean = strip_css_comments(css_text)
    depth = 0
    neg = 0
    i = 0
    n = len(clean)
    in_str: Optional[str] = None
    while i < n:
        ch = clean[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"'):
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth < 0:
                    neg += 1
        i += 1
    return depth, neg


def parse_css_rule_blocks(
    css_text: str,
) -> Iterable[Tuple[str, str, int, int, str]]:
    """Yield ``(at_context, selector_header, start_line, end_line, body)`` tuples."""
    clean = strip_css_comments(css_text)
    length = len(clean)

    def _line_at(offset: int) -> int:
        return clean.count("\n", 0, offset) + 1

    def _walk(start: int, end: int, context: str = "") -> Iterable[Tuple[str, str, int, int, str]]:
        pos = start
        while pos < end:
            while pos < end and clean[pos].isspace():
                pos += 1
            if pos >= end:
                break
            buf_start = pos
            depth_paren = 0
            in_str: Optional[str] = None
            found: Optional[str] = None
            while pos < end:
                ch = clean[pos]
                if in_str:
                    if ch == "\\" and pos + 1 < end:
                        pos += 2
                        continue
                    if ch == in_str:
                        in_str = None
                else:
                    if ch in ("'", '"'):
                        in_str = ch
                    elif ch == "(":
                        depth_paren += 1
                    elif ch == ")" and depth_paren > 0:
                        depth_paren -= 1
                    elif depth_paren == 0 and ch in (";", "{"):
                        found = ch
                        break
                pos += 1
            header = clean[buf_start:pos].strip()
            if found == ";":
                pos += 1
                continue
            if found == "{":
                body_start = pos + 1
                brace = 1
                pos += 1
                in_str = None
                while pos < end and brace > 0:
                    ch = clean[pos]
                    if in_str:
                        if ch == "\\" and pos + 1 < end:
                            pos += 2
                            continue
                        if ch == in_str:
                            in_str = None
                    else:
                        if ch in ("'", '"'):
                            in_str = ch
                        elif ch == "{":
                            brace += 1
                        elif ch == "}":
                            brace -= 1
                    pos += 1
                body_end = max(body_start, pos - 1)
                body = clean[body_start:body_end]
                sline = _line_at(buf_start)
                eline = _line_at(pos)
                if header.startswith("@"):
                    low = header.lower()
                    if low.startswith("@media") or low.startswith("@supports") or low.startswith("@layer"):
                        yield from _walk(body_start, body_end, context=header)
                else:
                    yield (context, header, sline, eline, body)
            else:
                break

    yield from _walk(0, length)


def split_selector_list(header: str) -> List[str]:
    """Split a comma-separated CSS selector header respecting () and []."""
    parts: List[str] = []
    cur: List[str] = []
    paren = 0
    bracket = 0
    in_str: Optional[str] = None
    for ch in header:
        if in_str:
            cur.append(ch)
            if ch == in_str:
                in_str = None
        elif ch in ("'", '"'):
            in_str = ch
            cur.append(ch)
        elif ch == "(":
            paren += 1
            cur.append(ch)
        elif ch == ")":
            if paren > 0:
                paren -= 1
            cur.append(ch)
        elif ch == "[":
            bracket += 1
            cur.append(ch)
        elif ch == "]":
            if bracket > 0:
                bracket -= 1
            cur.append(ch)
        elif ch == "," and paren == 0 and bracket == 0:
            joined = "".join(cur).strip()
            if joined:
                parts.append(joined)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def extract_selector_tokens(selector: str) -> Tuple[List[str], List[str]]:
    """Return ``(classes, ids)`` referenced in ``selector`` outside ``[...]``."""
    no_attr = re.sub(r"\[[^\]]*\]", " ", selector)
    classes = re.findall(r"\.([A-Za-z_-][A-Za-z0-9_-]*)", no_attr)
    ids = re.findall(r"#([A-Za-z_-][A-Za-z0-9_-]*)", no_attr)
    return classes, ids


def _collect_tokens_from_text(
    text: str,
    *,
    is_script_or_template: bool,
    used_classes: Set[str],
    used_ids: Set[str],
) -> None:
    for _, val in _CLASS_ATTR_RE.findall(text):
        cleaned = re.sub(r"\{\{.*?\}\}|\{%.*?%\}|\$\{.*?\}", " ", val, flags=re.S)
        for tok in cleaned.split():
            if _IDENT_RE.fullmatch(tok):
                used_classes.add(tok)

    for _, val in _ID_ATTR_RE.findall(text):
        cleaned = re.sub(r"\{\{.*?\}\}|\{%.*?%\}|\$\{.*?\}", " ", val, flags=re.S)
        for tok in cleaned.split():
            if _IDENT_RE.fullmatch(tok):
                used_ids.add(tok)

    if not is_script_or_template:
        return

    for _, quoted in _QUOTED_STR_RE.findall(text):
        for cls in re.findall(r"\.([A-Za-z_-][A-Za-z0-9_-]*)", quoted):
            used_classes.add(cls)
        for id_name in re.findall(r"#([A-Za-z_-][A-Za-z0-9_-]*)", quoted):
            used_ids.add(id_name)

    for block in re.findall(r"classList\.(?:add|remove|toggle|contains)\(([^)]+)\)", text):
        for lit in re.findall(r'["\']([A-Za-z_-][A-Za-z0-9_-]*)["\']', block):
            used_classes.add(lit)

    for val in re.findall(r'className\s*[+]?=\s*["\']([^"\']+)["\']', text):
        for tok in val.split():
            if _IDENT_RE.fullmatch(tok):
                used_classes.add(tok)

    for tmpl in re.findall(r"className\s*[+]?=\s*`([^`]+)`", text):
        cleaned = re.sub(r"\$\{[^}]+\}", " ", tmpl)
        for tok in cleaned.split():
            if _IDENT_RE.fullmatch(tok):
                used_classes.add(tok)

    for id_name in re.findall(r'getElementById\(\s*["\']([A-Za-z_-][A-Za-z0-9_-]*)["\']\s*\)', text):
        used_ids.add(id_name)

    for expr in re.findall(r"\{\{[^}]+\}\}", text):
        for lit in re.findall(r'["\']([^"\']+)["\']', expr):
            for tok in lit.split():
                if _IDENT_RE.fullmatch(tok):
                    used_classes.add(tok)


def collect_referenced_selectors(repo_root: pathlib.Path) -> Tuple[Set[str], Set[str]]:
    """Scan templates, JS modules, and Python HTML builders for referenced classes/IDs."""
    used_classes: Set[str] = set()
    used_ids: Set[str] = set()

    tpl_js_dirs = ("templates", "static/js")
    py_dirs = ("routes", "blueprints", "utils", "agents", "services")

    for rel_dir in tpl_js_dirs:
        base = repo_root / rel_dir
        if not base.exists():
            continue
        for file_path in base.rglob("*"):
            if file_path.is_file() and file_path.suffix in (".html", ".js", ".mjs"):
                _collect_tokens_from_text(
                    file_path.read_text(encoding="utf-8", errors="ignore"),
                    is_script_or_template=True,
                    used_classes=used_classes,
                    used_ids=used_ids,
                )

    for rel_dir in py_dirs:
        base = repo_root / rel_dir
        if not base.exists():
            continue
        for file_path in base.rglob("*.py"):
            _collect_tokens_from_text(
                file_path.read_text(encoding="utf-8", errors="ignore"),
                is_script_or_template=False,
                used_classes=used_classes,
                used_ids=used_ids,
            )

    app_py = repo_root / "app.py"
    if app_py.exists():
        _collect_tokens_from_text(
            app_py.read_text(encoding="utf-8", errors="ignore"),
            is_script_or_template=False,
            used_classes=used_classes,
            used_ids=used_ids,
        )

    return used_classes, used_ids


def load_css_allowlist(allowlist_path: pathlib.Path) -> Dict[str, Any]:
    """Load and compile `.css-unused-allowlist.json` patterns and exact names."""
    if not allowlist_path.exists():
        return {"patterns": [], "exact_classes": {}, "exact_ids": {}}

    raw = json.loads(allowlist_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Allowlist JSON must be an object.")

    patterns: List[Tuple[re.Pattern[str], str]] = []
    for item in raw.get("dynamic_patterns") or []:
        pat = str(item.get("pattern") or "").strip()
        reason = str(item.get("reason") or "Dynamic class pattern").strip()
        if pat:
            patterns.append((re.compile(pat), reason))

    exact_classes: Dict[str, str] = {}
    for item in raw.get("exact_classes") or []:
        name = str(item.get("name") or "").strip()
        reason = str(item.get("reason") or "Allowlisted class").strip()
        if name:
            exact_classes[name] = reason

    exact_ids: Dict[str, str] = {}
    for item in raw.get("exact_ids") or []:
        name = str(item.get("name") or "").strip()
        reason = str(item.get("reason") or "Allowlisted ID").strip()
        if name:
            exact_ids[name] = reason

    return {
        "patterns": patterns,
        "exact_classes": exact_classes,
        "exact_ids": exact_ids,
    }


def _match_allowlist_token(
    token: str, *, is_id: bool, allowlist: Dict[str, Any]
) -> Optional[str]:
    if is_id:
        if token in allowlist["exact_ids"]:
            return allowlist["exact_ids"][token]
        return None
    if token in allowlist["exact_classes"]:
        return allowlist["exact_classes"][token]
    for regex, reason in allowlist["patterns"]:
        if regex.match(token):
            return reason
    return None


def audit_css_usage(
    repo_root: pathlib.Path,
    *,
    css_dir: Optional[pathlib.Path] = None,
    allowlist_path: Optional[pathlib.Path] = None,
    css_files: Optional[Sequence[pathlib.Path]] = None,
) -> Dict[str, Any]:
    """Audit all CSS files for unmatched selectors, empty blocks, and structural errors."""
    target_css_dir = css_dir or (repo_root / "static" / "css")
    target_allowlist = allowlist_path or (repo_root / ".css-unused-allowlist.json")
    files = list(css_files) if css_files is not None else sorted(target_css_dir.glob("*.css"))

    used_classes, used_ids = collect_referenced_selectors(repo_root)
    allowlist = load_css_allowlist(target_allowlist)

    findings: List[UnmatchedSelectorFinding] = []
    syntax_errors: List[Dict[str, Any]] = []
    empty_blocks: List[Dict[str, Any]] = []
    duplicate_selectors_in_scope: List[Dict[str, Any]] = []

    total_rules = 0
    total_selectors = 0

    for css_file in files:
        try:
            rel_file = css_file.resolve().relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            rel_file = css_file.name

        text = css_file.read_text(encoding="utf-8")
        depth, neg = check_css_brace_balance(text)
        if depth != 0 or neg > 0:
            syntax_errors.append(
                {
                    "file": rel_file,
                    "final_brace_depth": depth,
                    "negative_excursions": neg,
                }
            )

        scope_selectors: Dict[Tuple[str, str], List[int]] = defaultdict(list)

        for ctx, header, sline, eline, body in parse_css_rule_blocks(text):
            total_rules += 1
            if not body.strip():
                empty_blocks.append(
                    {"file": rel_file, "line": sline, "selector": header}
                )

            for sel in split_selector_list(header):
                total_selectors += 1
                norm_sel = re.sub(r"\s+", " ", sel.strip())
                scope_selectors[(ctx, norm_sel)].append(sline)

                classes, ids = extract_selector_tokens(sel)
                if not classes and not ids:
                    continue

                missing_cls = [c for c in classes if c not in used_classes]
                missing_ids = [i for i in ids if i not in used_ids]
                if not missing_cls and not missing_ids:
                    continue

                reasons: List[str] = []
                all_allowlisted = True
                for cls_name in missing_cls:
                    reason = _match_allowlist_token(cls_name, is_id=False, allowlist=allowlist)
                    if reason is None:
                        all_allowlisted = False
                    else:
                        reasons.append(f".{cls_name}: {reason}")
                for id_name in missing_ids:
                    reason = _match_allowlist_token(id_name, is_id=True, allowlist=allowlist)
                    if reason is None:
                        all_allowlisted = False
                    else:
                        reasons.append(f"#{id_name}: {reason}")

                findings.append(
                    UnmatchedSelectorFinding(
                        file=rel_file,
                        line=sline,
                        end_line=eline,
                        context=ctx or "root",
                        selector=norm_sel,
                        missing_classes=missing_cls,
                        missing_ids=missing_ids,
                        allowlisted=all_allowlisted,
                        allowlist_reasons=sorted(set(reasons)),
                    )
                )

        for (ctx, norm_sel), line_nums in scope_selectors.items():
            if len(line_nums) > 1 and ctx == "":
                duplicate_selectors_in_scope.append(
                    {
                        "file": rel_file,
                        "context": "root",
                        "selector": norm_sel,
                        "lines": line_nums,
                    }
                )

    unallowlisted = [f for f in findings if not f.allowlisted]
    allowlisted = [f for f in findings if f.allowlisted]
    passed = not syntax_errors and not empty_blocks and not unallowlisted

    return {
        "passed": passed,
        "files_scanned": [
            f.resolve().relative_to(repo_root.resolve()).as_posix()
            if f.resolve().is_relative_to(repo_root.resolve())
            else f.name
            for f in files
        ],
        "total_rules": total_rules,
        "total_selectors": total_selectors,
        "matched_classes_count": len(used_classes),
        "matched_ids_count": len(used_ids),
        "unmatched_total": len(findings),
        "unallowlisted_unused_count": len(unallowlisted),
        "allowlisted_dynamic_count": len(allowlisted),
        "syntax_errors": syntax_errors,
        "empty_blocks": empty_blocks,
        "duplicate_root_selectors": duplicate_selectors_in_scope,
        "unallowlisted_selectors": [f.to_dict() for f in unallowlisted],
        "allowlisted_selectors": [f.to_dict() for f in allowlisted],
    }


def format_css_audit_markdown(report: Dict[str, Any]) -> str:
    """Format a human-readable Markdown report of CSS selector audit results."""
    status = "PASSED" if report["passed"] else "FAILED"
    lines = [
        f"# CSS Selector Usage & Hygiene Report — {status}",
        "",
        f"- **Stylesheets scanned:** {len(report['files_scanned'])}",
        f"- **Total CSS rule blocks:** {report['total_rules']}",
        f"- **Total CSS selectors checked:** {report['total_selectors']}",
        f"- **Unmatched selectors (un-allowlisted):** {report['unallowlisted_unused_count']}",
        f"- **Allowlisted dynamic/runtime/contract selectors:** {report['allowlisted_dynamic_count']}",
        f"- **Syntax / brace balance errors:** {len(report['syntax_errors'])}",
        f"- **Empty rule blocks:** {len(report['empty_blocks'])}",
        "",
    ]

    if report["unallowlisted_selectors"]:
        lines.extend(
            [
                "## Unmatched Selectors Matching No Template or Script",
                "",
                "| File | Line | Scope | Selector | Unmatched Tokens |",
                "|---|---:|---|---|---|",
            ]
        )
        for item in report["unallowlisted_selectors"]:
            toks = [f".{c}" for c in item["missing_classes"]] + [
                f"#{i}" for i in item["missing_ids"]
            ]
            lines.append(
                f"| `{item['file']}` | {item['line']} | `{item['context']}` | "
                f"`{item['selector']}` | {', '.join(toks)} |"
            )
        lines.append("")
    else:
        lines.extend(
            [
                "## Unmatched Selectors Matching No Template or Script",
                "",
                "None — all non-allowlisted CSS selectors match active templates, scripts, or HTML emitters.",
                "",
            ]
        )

    lines.extend(
        [
            "## Allowlisted Dynamic, Utility & Test-Contract Selectors",
            "",
            "| File | Line | Selector | Allowlist Justification |",
            "|---|---:|---|---|",
        ]
    )
    for item in report["allowlisted_selectors"]:
        reason = "; ".join(item["allowlist_reasons"])
        lines.append(
            f"| `{item['file']}` | {item['line']} | `{item['selector']}` | {reason} |"
        )
    lines.append("")
    return "\n".join(lines)
