"""
Template Syntax & url_for() Endpoint Audit Utility (#2308)
==========================================================
Validates all Jinja2 HTML templates for:
1. Template syntax correctness via Jinja2's parser.
2. Every literal `url_for('<endpoint>', ...)` call resolving to an existing
   application endpoint.
3. Every dynamic `url_for(<expr>, ...)` call being explicitly allowlisted with
   a documented reason in `.template-url-for-allowlist.json`.

Every violation reports `<template_path>:<line>` so failures pinpoint the exact
file and line number before any user hits a runtime `TemplateSyntaxError` or
Werkzeug `BuildError`.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Collection, Dict, List, Optional, Set, Tuple

from jinja2 import Environment, TemplateSyntaxError, nodes

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATES_DIR = PROJECT_ROOT / "templates"
DEFAULT_ALLOWLIST_PATH = PROJECT_ROOT / ".template-url-for-allowlist.json"

# Mirror backwards-compatible aliases wired in routes/__init__.py
BLUEPRINT_ALIASES: Dict[str, str] = {
    "resume": "analysis",
    "analysis": "resume",
    "practice": "coding_practice",
    "coding_practice": "practice",
}

ROUTE_DECORATOR_ATTRS: Set[str] = {
    "route",
    "get",
    "post",
    "put",
    "delete",
    "patch",
}

EXPLICIT_COMPAT_ENDPOINTS: Set[str] = {
    "static",
    "preparation_notes_view",
    "interview_notes_view",
}


@dataclass(frozen=True)
class SyntaxViolation:
    """Represents a Jinja2 syntax error in a template file."""

    path: str
    line: int
    message: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: TemplateSyntaxError: {self.message}"


@dataclass(frozen=True)
class UrlForCall:
    """Represents an extracted `url_for(...)` call in a Jinja2 template."""

    path: str
    line: int
    endpoint: Optional[str]
    is_dynamic: bool
    expression: str


@dataclass(frozen=True)
class EndpointViolation:
    """Represents an unresolved literal endpoint or un-allowlisted dynamic url_for."""

    path: str
    line: int
    kind: str  # "missing_endpoint" | "unallowlisted_dynamic" | "invalid_allowlist"
    detail: str

    def format(self) -> str:
        return f"{self.path}:{self.line}: {self.detail}"


@dataclass(frozen=True)
class DynamicAllowlistRule:
    """Allowlist entry authorizing a dynamic `url_for(<expr>)` call with a reason."""

    expression: str
    reason: str
    path: str = "*"
    match: str = "exact"  # "exact" | "regex"

    def matches(self, call: UrlForCall) -> bool:
        if self.path not in ("*", "", call.path):
            return False
        if self.match == "regex":
            return bool(re.search(self.expression, call.expression))
        return call.expression == self.expression


@dataclass
class TemplateAuditReport:
    """Aggregated outcome of syntax, endpoint, and allowlist verification."""

    templates_checked: int = 0
    static_calls_checked: int = 0
    dynamic_calls_checked: int = 0
    syntax_violations: List[SyntaxViolation] = field(default_factory=list)
    endpoint_violations: List[EndpointViolation] = field(default_factory=list)
    allowlist_errors: List[str] = field(default_factory=list)
    allowlisted_dynamic_calls: List[Tuple[UrlForCall, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return (
            not self.syntax_violations
            and not self.endpoint_violations
            and not self.allowlist_errors
        )

    def format_failures(self) -> str:
        lines: List[str] = []
        for item in self.syntax_violations:
            lines.append(item.format())
        for item in self.endpoint_violations:
            lines.append(item.format())
        for err in self.allowlist_errors:
            lines.append(f"allowlist: {err}")
        return "\n".join(lines)


def _create_jinja_env() -> Environment:
    """Creates a lightweight Jinja2 environment solely for template parsing."""
    return Environment(autoescape=True)


def _iter_template_files(templates_dir: Path) -> List[Path]:
    """Returns all HTML templates under `templates_dir` in deterministic sorted order."""
    if not templates_dir.exists():
        return []
    return sorted(p for p in templates_dir.rglob("*.html") if p.is_file())


def _relative_posix(path: Path, root_dir: Path) -> str:
    try:
        return path.resolve().relative_to(root_dir.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def check_template_syntax(
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
    root_dir: Path = PROJECT_ROOT,
) -> Tuple[int, List[SyntaxViolation]]:
    """
    Parses every HTML template under `templates_dir` with Jinja2.

    Returns `(templates_checked, syntax_violations)`.
    """
    env = _create_jinja_env()
    files = _iter_template_files(templates_dir)
    violations: List[SyntaxViolation] = []

    for file_path in files:
        source = file_path.read_text(encoding="utf-8")
        rel_path = _relative_posix(file_path, root_dir)
        try:
            env.parse(source, name=rel_path)
        except TemplateSyntaxError as exc:
            violations.append(
                SyntaxViolation(
                    path=rel_path,
                    line=exc.lineno or 1,
                    message=exc.message or str(exc),
                )
            )

    return len(files), violations


def _extract_call_expression(lines: List[str], lineno: int, ep_node: nodes.Node) -> str:
    """Extracts a concise, deterministic string representation of a dynamic endpoint arg."""
    if isinstance(ep_node, nodes.Name):
        return ep_node.name
    if isinstance(ep_node, nodes.Getattr):
        base = _extract_call_expression(lines, lineno, ep_node.node)
        return f"{base}.{ep_node.attr}"
    if isinstance(ep_node, nodes.Const):
        return repr(ep_node.value)
    if 1 <= lineno <= len(lines):
        snippet = lines[lineno - 1]
        match = re.search(r"url_for\(\s*([^,)]+)", snippet)
        if match:
            return match.group(1).strip()
    return type(ep_node).__name__


def extract_url_for_calls_from_source(
    source: str,
    rel_path: str,
    env: Optional[Environment] = None,
) -> List[UrlForCall]:
    """
    Extracts every `url_for(...)` call in a Jinja2 template using the Jinja2 AST.

    Raises `TemplateSyntaxError` if the template cannot be parsed.
    """
    jinja_env = env or _create_jinja_env()
    ast_tree = jinja_env.parse(source, name=rel_path)
    source_lines = source.splitlines()
    calls: List[UrlForCall] = []

    for node in ast_tree.find_all(nodes.Call):
        if not (isinstance(node.node, nodes.Name) and node.node.name == "url_for"):
            continue

        ep_node: Optional[nodes.Node] = None
        if node.args:
            ep_node = node.args[0]
        else:
            for kw in node.kwargs:
                if kw.key == "endpoint":
                    ep_node = kw.value
                    break

        if ep_node is None:
            calls.append(
                UrlForCall(
                    path=rel_path,
                    line=node.lineno,
                    endpoint=None,
                    is_dynamic=True,
                    expression="<missing-endpoint-arg>",
                )
            )
            continue

        if isinstance(ep_node, nodes.Const) and isinstance(ep_node.value, str):
            calls.append(
                UrlForCall(
                    path=rel_path,
                    line=node.lineno,
                    endpoint=ep_node.value,
                    is_dynamic=False,
                    expression=repr(ep_node.value),
                )
            )
        else:
            expr = _extract_call_expression(source_lines, node.lineno, ep_node)
            calls.append(
                UrlForCall(
                    path=rel_path,
                    line=node.lineno,
                    endpoint=None,
                    is_dynamic=True,
                    expression=expr,
                )
            )

    calls.sort(key=lambda item: (item.line, item.endpoint or item.expression))
    return calls


def extract_url_for_calls(
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
    root_dir: Path = PROJECT_ROOT,
) -> Tuple[List[UrlForCall], List[SyntaxViolation]]:
    """Extracts `url_for(...)` calls across all HTML templates under `templates_dir`."""
    env = _create_jinja_env()
    calls: List[UrlForCall] = []
    syntax_violations: List[SyntaxViolation] = []

    for file_path in _iter_template_files(templates_dir):
        rel_path = _relative_posix(file_path, root_dir)
        source = file_path.read_text(encoding="utf-8")
        try:
            calls.extend(extract_url_for_calls_from_source(source, rel_path, env=env))
        except TemplateSyntaxError as exc:
            syntax_violations.append(
                SyntaxViolation(
                    path=rel_path,
                    line=exc.lineno or 1,
                    message=exc.message or str(exc),
                )
            )

    return calls, syntax_violations


def load_dynamic_allowlist(
    allowlist_path: Path = DEFAULT_ALLOWLIST_PATH,
) -> Tuple[List[DynamicAllowlistRule], List[str]]:
    """
    Loads `.template-url-for-allowlist.json` and validates that every entry
    includes a non-empty `expression` and documented `reason`.
    """
    if not allowlist_path.exists():
        return [], []

    try:
        raw = json.loads(allowlist_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"Failed to parse {allowlist_path.name}: {exc}"]

    entries = raw.get("dynamic_endpoints")
    if entries is None:
        return [], [f"{allowlist_path.name} missing 'dynamic_endpoints' list."]
    if not isinstance(entries, list):
        return [], [f"{allowlist_path.name} 'dynamic_endpoints' must be a list."]

    rules: List[DynamicAllowlistRule] = []
    errors: List[str] = []

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"dynamic_endpoints[{idx}] must be an object.")
            continue
        expr = str(entry.get("expression") or "").strip()
        reason = str(entry.get("reason") or "").strip()
        path = str(entry.get("path") or "*").strip() or "*"
        match = str(entry.get("match") or "exact").strip() or "exact"

        if not expr:
            errors.append(f"dynamic_endpoints[{idx}] missing non-empty 'expression'.")
            continue
        if not reason:
            errors.append(
                f"dynamic_endpoints[{idx}] ({expr}) missing required 'reason'."
            )
            continue
        if match not in ("exact", "regex"):
            errors.append(
                f"dynamic_endpoints[{idx}] ({expr}) has invalid match mode '{match}'."
            )
            continue
        if match == "regex":
            try:
                re.compile(expr)
            except re.error as exc:
                errors.append(
                    f"dynamic_endpoints[{idx}] ({expr}) invalid regex: {exc}"
                )
                continue

        rules.append(
            DynamicAllowlistRule(
                expression=expr,
                reason=reason,
                path=path,
                match=match,
            )
        )

    return rules, errors


def _extract_routes_via_regex_fallback(source: str) -> Set[str]:
    """Fallback route extractor for Python modules with pre-existing syntax issues."""
    endpoints: Set[str] = set()
    bp_vars: Dict[str, str] = {}
    for var, bp_name in re.findall(
        r"(\w+)\s*=\s*Blueprint\(\s*['\"]([^'\"]+)['\"]", source
    ):
        bp_vars[var] = bp_name

    pattern = re.compile(
        r"@(\w+)\.(?:route|get|post|put|delete|patch)\([^\)]*\)\s*(?:@[^\n]+\s*)*def\s+(\w+)\s*\(",
        re.MULTILINE,
    )
    for target, func_name in pattern.findall(source):
        if target in bp_vars:
            bp_name = bp_vars[target]
            endpoints.add(f"{bp_name}.{func_name}")
            endpoints.add(func_name)
        else:
            endpoints.add(func_name)
    return endpoints


def _add_endpoint_with_aliases(endpoints: Set[str], ep: str) -> None:
    """Adds endpoint plus bare and blueprint-alias variants matching routes/__init__.py."""
    endpoints.add(ep)
    if "." in ep:
        prefix, bare = ep.split(".", 1)
        endpoints.add(bare)
        if prefix in BLUEPRINT_ALIASES:
            endpoints.add(f"{BLUEPRINT_ALIASES[prefix]}.{bare}")


def discover_static_endpoints(root_dir: Path = PROJECT_ROOT) -> Set[str]:
    """
    Statically extracts Flask route and blueprint endpoint names from Python
    route modules without requiring runtime Flask initialization.
    """
    endpoints: Set[str] = set(EXPLICIT_COMPAT_ENDPOINTS)
    py_files: List[Path] = []

    app_py = root_dir / "app.py"
    if app_py.is_file():
        py_files.append(app_py)
    for folder in ("routes", "blueprints"):
        folder_path = root_dir / folder
        if folder_path.is_dir():
            py_files.extend(sorted(folder_path.glob("*.py")))

    for py_file in py_files:
        source = py_file.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(source, filename=str(py_file))
        except SyntaxError:
            for ep in _extract_routes_via_regex_fallback(source):
                _add_endpoint_with_aliases(endpoints, ep)
            continue

        bp_vars: Dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                if (
                    isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "Blueprint"
                    and node.value.args
                    and isinstance(node.value.args[0], ast.Constant)
                    and isinstance(node.value.args[0].value, str)
                ):
                    bp_name = node.value.args[0].value
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            bp_vars[target.id] = bp_name

        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for dec in node.decorator_list:
                    if (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr in ROUTE_DECORATOR_ATTRS
                    ):
                        ep_name = node.name
                        for kw in dec.keywords:
                            if (
                                kw.arg == "endpoint"
                                and isinstance(kw.value, ast.Constant)
                                and isinstance(kw.value.value, str)
                            ):
                                ep_name = kw.value.value
                                break

                        target_obj = (
                            dec.func.value.id
                            if isinstance(dec.func.value, ast.Name)
                            else None
                        )
                        if target_obj and target_obj in bp_vars:
                            _add_endpoint_with_aliases(
                                endpoints, f"{bp_vars[target_obj]}.{ep_name}"
                            )
                        else:
                            _add_endpoint_with_aliases(endpoints, ep_name)
            elif isinstance(node, ast.Call):
                if (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "add_url_rule"
                ):
                    for kw in node.keywords:
                        if (
                            kw.arg == "endpoint"
                            and isinstance(kw.value, ast.Constant)
                            and isinstance(kw.value.value, str)
                        ):
                            _add_endpoint_with_aliases(endpoints, kw.value.value)

    return endpoints


def discover_registered_endpoints(
    root_dir: Path = PROJECT_ROOT,
    app: Any = None,
    prefer_flask_app: bool = True,
) -> Tuple[Set[str], str]:
    """
    Returns `(registered_endpoints, source_label)` using Flask's `app.view_functions`
    when available and importable, falling back cleanly to static AST route
    discovery when Flask is unavailable.
    """
    if app is not None:
        endpoints = set(app.view_functions.keys())
        endpoints.add("static")
        for ep in list(endpoints):
            _add_endpoint_with_aliases(endpoints, ep)
        return endpoints, "flask_app_instance"

    if prefer_flask_app:
        try:
            from app import app as imported_app

            endpoints = set(imported_app.view_functions.keys())
            endpoints.add("static")
            for ep in list(endpoints):
                _add_endpoint_with_aliases(endpoints, ep)
            return endpoints, "flask_app_import"
        except Exception:
            pass

    return discover_static_endpoints(root_dir=root_dir), "static_ast_discovery"


def audit_templates(
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
    root_dir: Path = PROJECT_ROOT,
    allowlist_path: Path = DEFAULT_ALLOWLIST_PATH,
    registered_endpoints: Optional[Collection[str]] = None,
    app: Any = None,
) -> TemplateAuditReport:
    """
    Runs the full template syntax check, `url_for()` endpoint verification,
    and dynamic endpoint allowlist audit.
    """
    report = TemplateAuditReport()

    files = _iter_template_files(templates_dir)
    report.templates_checked = len(files)

    calls, syntax_violations = extract_url_for_calls(
        templates_dir=templates_dir,
        root_dir=root_dir,
    )
    report.syntax_violations.extend(syntax_violations)

    allowlist_rules, allowlist_errors = load_dynamic_allowlist(allowlist_path)
    report.allowlist_errors.extend(allowlist_errors)

    if registered_endpoints is not None:
        known_endpoints = set(registered_endpoints)
    else:
        known_endpoints, _ = discover_registered_endpoints(
            root_dir=root_dir,
            app=app,
        )

    for call in calls:
        if call.is_dynamic:
            report.dynamic_calls_checked += 1
            matched_rule = next(
                (rule for rule in allowlist_rules if rule.matches(call)),
                None,
            )
            if matched_rule is None:
                report.endpoint_violations.append(
                    EndpointViolation(
                        path=call.path,
                        line=call.line,
                        kind="unallowlisted_dynamic",
                        detail=(
                            f"un-allowlisted dynamic url_for expression "
                            f"'{call.expression}'"
                        ),
                    )
                )
            else:
                report.allowlisted_dynamic_calls.append((call, matched_rule.reason))
        else:
            report.static_calls_checked += 1
            assert call.endpoint is not None
            if call.endpoint not in known_endpoints:
                report.endpoint_violations.append(
                    EndpointViolation(
                        path=call.path,
                        line=call.line,
                        kind="missing_endpoint",
                        detail=f"unknown url_for endpoint '{call.endpoint}'",
                    )
                )

    return report
