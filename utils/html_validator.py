"""
HTML Validation & Baseline Engine (#2322).
=========================================
Renders or inspects HTML pages and validates:
  - Duplicate element IDs (`duplicate-id`)
  - Missing form control labels (`missing-form-label`)
  - Unclosed, stray, or mismatched tags (`unclosed-tag`, `stray-end-tag`, `mismatched-end-tag`)
  - Missing image `alt` attributes (`missing-alt-text`)
  - Basic document metadata (`html-has-lang`, `document-title`)

Strict Policy:
  `duplicate-id` and `missing-form-label` belong to `NEVER_BASELINED_RULES` and
  cannot be suppressed by a baseline file — they always fail validation.
  Other legacy HTML findings can be tracked in `.html-validator-baseline.json`.
"""

from __future__ import annotations

import json
import pathlib
from collections import Counter
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

NEVER_BASELINED_RULES: frozenset[str] = frozenset({"duplicate-id", "missing-form-label"})

VOID_ELEMENTS: frozenset[str] = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})

OPTIONAL_END_TAGS: frozenset[str] = frozenset({
    "colgroup", "dd", "dt", "optgroup", "option", "tbody", "td", "tfoot", "th", "thead", "tr",
})

SVG_SELF_OR_FOREIGN: frozenset[str] = frozenset({
    "svg", "path", "circle", "rect", "line", "polyline", "polygon", "ellipse",
    "g", "defs", "clippath", "lineargradient", "radialgradient", "stop", "use", "symbol",
})


@dataclass
class HTMLViolation:
    rule_id: str
    severity: str
    page_name: str
    template_name: str
    line: int
    column: int
    element: str
    detail_key: str
    message: str

    @property
    def fingerprint(self) -> str:
        return f"{self.template_name}|{self.rule_id}|{self.detail_key}"

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["fingerprint"] = self.fingerprint
        return payload


class _StrictHTML5Validator(HTMLParser):
    """Streaming HTML5 structural, duplicate-ID, alt-text, and form-label validator."""

    def __init__(self, *, page_name: str, template_name: str) -> None:
        super().__init__(convert_charrefs=False)
        self.page_name = page_name
        self.template_name = template_name
        self.violations: List[HTMLViolation] = []

        self._stack: List[Tuple[str, int, int, str]] = []
        self._seen_ids: Dict[str, Tuple[int, str]] = {}
        self._all_ids: Dict[str, str] = {}
        self._label_for_ids: Set[str] = set()
        self._controls: List[Dict[str, Any]] = []
        self._html_attrs: Optional[Dict[str, str]] = None
        self._title_count = 0
        self._title_text_len = 0
        self._in_title = False
        self._in_svg = 0
        self._id_text_capture: Optional[str] = None
        self._id_text_chunks: List[str] = []

    def _add(
        self,
        *,
        rule_id: str,
        severity: str,
        line: int,
        column: int,
        element: str,
        detail_key: str,
        message: str,
    ) -> None:
        self.violations.append(
            HTMLViolation(
                rule_id=rule_id,
                severity=severity,
                page_name=self.page_name,
                template_name=self.template_name,
                line=line,
                column=column,
                element=element,
                detail_key=detail_key,
                message=message,
            )
        )

    @staticmethod
    def _attrs_dict(attrs: List[Tuple[str, Optional[str]]]) -> Dict[str, Optional[str]]:
        out: Dict[str, Optional[str]] = {}
        for k, v in attrs:
            key = str(k).strip().lower()
            if key and key not in out:
                out[key] = v
        return out

    def _inside_label(self) -> bool:
        return any(tag == "label" for tag, _, _, _ in self._stack)

    def _inside_hidden_aria(self) -> bool:
        return any("aria-hidden=true" in meta for _, _, _, meta in self._stack)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._process_open_tag(tag, attrs, self_closing=False)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self._process_open_tag(tag, attrs, self_closing=True)

    def _process_open_tag(
        self,
        raw_tag: str,
        attrs: List[Tuple[str, Optional[str]]],
        *,
        self_closing: bool,
    ) -> None:
        tag = raw_tag.lower()
        line, col = self.getpos()
        attr_map = self._attrs_dict(attrs)

        if tag == "svg":
            if not self_closing:
                self._in_svg += 1
        elif self._in_svg > 0 and tag in SVG_SELF_OR_FOREIGN and not self_closing:
            pass

        el_id = (attr_map.get("id") or "").strip()
        if el_id:
            if el_id in self._seen_ids:
                first_line, first_tag = self._seen_ids[el_id]
                self._add(
                    rule_id="duplicate-id",
                    severity="error",
                    line=line,
                    column=col,
                    element=f"<{tag} id='{el_id}'>",
                    detail_key=f"id={el_id}",
                    message=(
                        f"Duplicate id='{el_id}' on <{tag}> (line {line}); "
                        f"first declared on <{first_tag}> (line {first_line})."
                    ),
                )
            else:
                self._seen_ids[el_id] = (line, tag)
                self._all_ids[el_id] = ""
                if self._id_text_capture is None:
                    self._id_text_capture = el_id
                    self._id_text_chunks = []

        if tag == "html":
            self._html_attrs = {k: (v or "") for k, v in attr_map.items()}
        elif tag == "title":
            self._title_count += 1
            if not self_closing:
                self._in_title = True
        elif tag == "label":
            for_id = (attr_map.get("for") or "").strip()
            if for_id:
                self._label_for_ids.add(for_id)
        elif tag in ("input", "select", "textarea"):
            ctrl_type = (attr_map.get("type") or "").strip().lower()
            is_hidden_type = tag == "input" and ctrl_type in ("hidden", "submit", "reset", "button", "image")
            is_aria_hidden = (attr_map.get("aria-hidden") or "").strip().lower() == "true" or self._inside_hidden_aria()
            if tag == "input" and ctrl_type in ("submit", "reset", "button"):
                has_btn_label = bool(
                    (attr_map.get("value") or "").strip()
                    or (attr_map.get("aria-label") or "").strip()
                    or (attr_map.get("title") or "").strip()
                    or (attr_map.get("aria-labelledby") or "").strip()
                )
                if not has_btn_label and not is_aria_hidden:
                    ident = el_id or (attr_map.get("name") or "") or ctrl_type
                    self._add(
                        rule_id="missing-form-label",
                        severity="error",
                        line=line,
                        column=col,
                        element=f"<input type='{ctrl_type}' id='{ident}'>",
                        detail_key=f"input-button:{ident}",
                        message=f"Input button '{ident}' lacks a visible value, aria-label, or title.",
                    )
            elif not is_hidden_type and not is_aria_hidden:
                self._controls.append({
                    "tag": tag,
                    "type": ctrl_type,
                    "id": el_id,
                    "name": (attr_map.get("name") or "").strip(),
                    "aria_label": (attr_map.get("aria-label") or "").strip(),
                    "aria_labelledby": (attr_map.get("aria-labelledby") or "").strip(),
                    "title": (attr_map.get("title") or "").strip(),
                    "wrapped_by_label": self._inside_label(),
                    "line": line,
                    "col": col,
                })
        elif tag == "img":
            is_decorative = (
                (attr_map.get("aria-hidden") or "").strip().lower() == "true"
                or (attr_map.get("role") or "").strip().lower() in ("presentation", "none")
            )
            if not is_decorative and "alt" not in attr_map:
                src = (attr_map.get("src") or "unknown").strip()
                self._add(
                    rule_id="missing-alt-text",
                    severity="error",
                    line=line,
                    column=col,
                    element=f"<img src='{src[:80]}'>",
                    detail_key=f"img:{src[:120]}",
                    message=f"<img> element (src='{src[:80]}') is missing an `alt` attribute.",
                )

        if self_closing or tag in VOID_ELEMENTS:
            return
        if self._in_svg > 0 and tag != "svg" and tag in SVG_SELF_OR_FOREIGN:
            # In HTML templates, SVG child elements may omit `/>`; track <svg> root cleanly
            return

        meta = f"aria-hidden={str(attr_map.get('aria-hidden') or '').strip().lower()}"
        self._stack.append((tag, line, col, meta))

    def handle_endtag(self, raw_tag: str) -> None:
        tag = raw_tag.lower()
        line, col = self.getpos()

        if tag == "title":
            self._in_title = False

        if tag == "svg":
            self._in_svg = max(0, self._in_svg - 1)
        elif self._in_svg > 0 and tag in SVG_SELF_OR_FOREIGN:
            return

        if tag in VOID_ELEMENTS:
            return

        if not self._stack:
            self._add(
                rule_id="stray-end-tag",
                severity="error",
                line=line,
                column=col,
                element=f"</{tag}>",
                detail_key=f"stray:{tag}",
                message=f"Stray closing tag </{tag}> with no matching open element.",
            )
            return

        top_tag, _, _, _ = self._stack[-1]
        if top_tag == tag:
            self._stack.pop()
            return

        # Pop auto-closable optional HTML5 tags if ancestor matches
        if tag not in OPTIONAL_END_TAGS and any(t == tag for t, _, _, _ in self._stack):
            while self._stack and self._stack[-1][0] in OPTIONAL_END_TAGS:
                self._stack.pop()
            if self._stack and self._stack[-1][0] == tag:
                self._stack.pop()
                return

        # Check if tag exists deeper in stack -> unclosed child element(s)
        matching_idx = None
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx][0] == tag:
                matching_idx = idx
                break

        if matching_idx is not None:
            while len(self._stack) - 1 > matching_idx:
                unclosed_tag, open_line, open_col, _ = self._stack.pop()
                self._add(
                    rule_id="unclosed-tag",
                    severity="error",
                    line=open_line,
                    column=open_col,
                    element=f"<{unclosed_tag}>",
                    detail_key=f"unclosed:{unclosed_tag}:before={tag}",
                    message=f"Unclosed <{unclosed_tag}> opened at line {open_line} before </{tag}> at line {line}.",
                )
            self._stack.pop()
        else:
            self._add(
                rule_id="stray-end-tag",
                severity="error",
                line=line,
                column=col,
                element=f"</{tag}>",
                detail_key=f"mismatched:{tag}:expected={top_tag}",
                message=f"Unexpected closing tag </{tag}> at line {line}; expected </{top_tag}>.",
            )

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self._title_text_len += len(data.strip())
        if self._id_text_capture and data.strip():
            self._id_text_chunks.append(data.strip())

    def close(self) -> None:
        super().close()
        if self._id_text_capture and self._id_text_capture in self._all_ids:
            self._all_ids[self._id_text_capture] = " ".join(self._id_text_chunks).strip()
            self._id_text_capture = None

        # Any tags left on stack at EOF (other than optional-end tags)
        while self._stack:
            unclosed_tag, open_line, open_col, _ = self._stack.pop()
            if unclosed_tag in OPTIONAL_END_TAGS:
                continue
            self._add(
                rule_id="unclosed-tag",
                severity="error",
                line=open_line,
                column=open_col,
                element=f"<{unclosed_tag}>",
                detail_key=f"eof-unclosed:{unclosed_tag}",
                message=f"Element <{unclosed_tag}> opened at line {open_line} was never closed.",
            )

        # Document-level checks when full <html> document is present
        if self._html_attrs is not None:
            if not self._html_attrs.get("lang", "").strip():
                self._add(
                    rule_id="html-has-lang",
                    severity="warning",
                    line=1,
                    column=0,
                    element="<html>",
                    detail_key="html:missing-lang",
                    message="Root <html> element is missing a non-empty `lang` attribute.",
                )
            if self._title_count > 0 and self._title_text_len == 0:
                self._add(
                    rule_id="document-title",
                    severity="warning",
                    line=1,
                    column=0,
                    element="<title>",
                    detail_key="title:empty",
                    message="Document <title> must not be empty.",
                )

        # Validate form control labels after collecting all <label for="..."> and IDs
        for ctrl in self._controls:
            ctrl_id = ctrl["id"]
            has_explicit_for = bool(ctrl_id and ctrl_id in self._label_for_ids)
            has_wrapped = bool(ctrl["wrapped_by_label"])
            has_aria_label = bool(ctrl["aria_label"])
            has_title = bool(ctrl["title"])
            has_labelledby = False
            if ctrl["aria_labelledby"]:
                for ref in ctrl["aria_labelledby"].split():
                    if ref in self._all_ids:
                        has_labelledby = True
                        break

            if not (has_explicit_for or has_wrapped or has_aria_label or has_labelledby or has_title):
                ident = ctrl_id or ctrl["name"] or ctrl["type"] or ctrl["tag"]
                self._add(
                    rule_id="missing-form-label",
                    severity="error",
                    line=ctrl["line"],
                    column=ctrl["col"],
                    element=f"<{ctrl['tag']} id='{ident}'>",
                    detail_key=f"control:{ctrl['tag']}:{ident}",
                    message=(
                        f"Form control '{ident}' (<{ctrl['tag']}>) at line {ctrl['line']} lacks a "
                        "<label for='...'>, wrapping <label>, aria-label, or aria-labelledby."
                    ),
                )


def validate_html_document(
    html_content: str,
    *,
    page_name: str = "page",
    template_name: str = "unknown.html",
) -> List[HTMLViolation]:
    """Validates rendered HTML for duplicate IDs, missing form labels, unclosed tags, and missing alt text."""
    validator = _StrictHTML5Validator(page_name=page_name, template_name=template_name)
    validator.feed(html_content or "")
    validator.close()
    return validator.violations


def load_baseline(baseline_path: pathlib.Path) -> Dict[str, Any]:
    """Loads `.html-validator-baseline.json` if it exists; returns normalized baseline structure."""
    if not baseline_path.exists():
        return {"schema_version": "1.0", "entries": []}
    data = json.loads(baseline_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"schema_version": "1.0", "entries": []}
    entries = data.get("entries") or []
    return {
        "schema_version": str(data.get("schema_version") or "1.0"),
        "entries": entries if isinstance(entries, list) else [],
    }


def save_baseline(
    baseline_path: pathlib.Path,
    violations: Sequence[HTMLViolation],
) -> int:
    """
    Writes suppressible (non-critical) violations to baseline JSON.
    `duplicate-id` and `missing-form-label` are NEVER added to the baseline.
    """
    suppressible = [v for v in violations if v.rule_id not in NEVER_BASELINED_RULES]
    counts: Counter[Tuple[str, str, str]] = Counter()
    meta_by_key: Dict[Tuple[str, str, str], str] = {}

    for v in suppressible:
        key = (v.template_name, v.rule_id, v.detail_key)
        counts[key] += 1
        meta_by_key.setdefault(key, v.message)

    entries = [
        {
            "template": tpl,
            "rule_id": rule_id,
            "detail_key": detail_key,
            "count": count,
            "sample_message": meta_by_key[(tpl, rule_id, detail_key)],
        }
        for (tpl, rule_id, detail_key), count in sorted(counts.items())
    ]
    payload = {
        "schema_version": "1.0",
        "rules_never_baselined": sorted(NEVER_BASELINED_RULES),
        "entries": entries,
    }
    baseline_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return len(entries)


def partition_violations_with_baseline(
    violations: Sequence[HTMLViolation],
    baseline_data: Dict[str, Any],
) -> Tuple[List[HTMLViolation], List[HTMLViolation]]:
    """
    Separates violations into `(failing_violations, baselined_violations)`.
    `duplicate-id` and `missing-form-label` ALWAYS land in `failing_violations`.
    """
    budget: Counter[Tuple[str, str, str]] = Counter()
    for entry in baseline_data.get("entries") or []:
        if not isinstance(entry, dict):
            continue
        tpl = str(entry.get("template") or "")
        rule = str(entry.get("rule_id") or "")
        detail = str(entry.get("detail_key") or "")
        if rule in NEVER_BASELINED_RULES or not tpl or not rule:
            continue
        budget[(tpl, rule, detail)] += max(1, int(entry.get("count", 1) or 1))

    failing: List[HTMLViolation] = []
    baselined: List[HTMLViolation] = []
    for v in violations:
        if v.rule_id in NEVER_BASELINED_RULES:
            failing.append(v)
            continue
        key = (v.template_name, v.rule_id, v.detail_key)
        if budget[key] > 0:
            budget[key] -= 1
            baselined.append(v)
        else:
            failing.append(v)

    return failing, baselined


def build_markdown_summary(
    page_results: Sequence[Dict[str, Any]],
    *,
    title: str = "HTML Validation Summary (#2322)",
) -> str:
    """
    Formats a GitHub Job Summary Markdown report listing every validated route,
    its rendered template name, rule counts, baselined counts, and failures.
    """
    total_pages = len(page_results)
    total_failing = sum(len(p.get("failing", [])) for p in page_results)
    total_baselined = sum(len(p.get("baselined", [])) for p in page_results)
    status_icon = "PASS" if total_failing == 0 else "FAIL"

    lines: List[str] = [
        f"## {title} — **{status_icon}**",
        "",
        f"- **Pages Validated:** {total_pages}",
        f"- **New / Non-Baselined Failures:** {total_failing}",
        f"- **Known Baselined Issues:** {total_baselined}",
        f"- **Rules Enforced Without Baseline:** `{'`, `'.join(sorted(NEVER_BASELINED_RULES))}`",
        "",
        "| Route | Template | HTTP | Duplicate IDs | Missing Labels | Tag Errors | Missing Alt | Failing | Baselined | Result |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    for p in page_results:
        failing = p.get("failing", [])
        baselined = p.get("baselined", [])
        all_v = [*failing, *baselined]
        dup_cnt = sum(1 for v in all_v if v["rule_id"] == "duplicate-id")
        lbl_cnt = sum(1 for v in all_v if v["rule_id"] == "missing-form-label")
        tag_cnt = sum(
            1 for v in all_v if v["rule_id"] in ("unclosed-tag", "stray-end-tag", "mismatched-end-tag")
        )
        alt_cnt = sum(1 for v in all_v if v["rule_id"] == "missing-alt-text")
        res = "PASS" if (not failing and p.get("status_code") == 200) else "FAIL"
        lines.append(
            f"| `{p.get('route', '')}` | `{p.get('template', 'unknown.html')}` | "
            f"{p.get('status_code', 0)} | {dup_cnt} | {lbl_cnt} | {tag_cnt} | {alt_cnt} | "
            f"{len(failing)} | {len(baselined)} | **{res}** |"
        )

    failing_items = [
        (p.get("template", "unknown.html"), p.get("route", ""), v)
        for p in page_results
        for v in p.get("failing", [])
    ]
    if failing_items:
        lines.extend(["", "### Failing HTML Violations", ""])
        for tpl, route, v in failing_items[:50]:
            lines.append(
                f"- `{tpl}` (`{route}`, line {v['line']}): **{v['rule_id']}** — {v['message']}"
            )
        if len(failing_items) > 50:
            lines.append(f"- ...and {len(failing_items) - 50} more violations.")

    return "\n".join(lines) + "\n"
