"""
Structured Logging, Correlation Tracing, and Sensitive Content Redaction System (#301).

Provides:
- Configurable log levels via LOG_LEVEL environment variable.
- Key-value, JSON, and standard text formatters with request ID correlation.
- Automatic Request ID assignment per HTTP request and response header echo.
- Sensitive data redaction filter preventing resume text, job description text,
  emails, and phone numbers from leaking into application logs, recording lengths and IDs instead.
"""

import os
import re
import sys
import json
import logging
import contextvars
import traceback
import urllib.parse
from datetime import datetime, timezone
from typing import Optional, List, Any, Dict, Iterable, Mapping

# Context variable for request correlation tracing outside Flask request context (e.g. background tasks)
_CURRENT_REQUEST_ID: contextvars.ContextVar[str] = contextvars.ContextVar("current_request_id", default="-")
_ACTIVE_SENSITIVE_TEXTS: contextvars.ContextVar[List[str]] = contextvars.ContextVar("active_sensitive_texts", default=[])

# Regular expressions for PII detection
EMAIL_REGEX = re.compile(
    r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
)

# Standard international, US/Canada, and Indian phone number patterns (at least 7 to 15 digits with formatting)
PHONE_REGEX = re.compile(
    r'(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b|\b(?:\+91[\s-]?)?[6-9]\d{9}\b'
)

# Labeled pattern matching for logs explicitly passing resume or job description content
RESUME_LABELED_REGEX = re.compile(
    r'(?i)\b(resume(?:_text|_content|_raw)?|resume)\s*[:=]\s*(["\']?)([\s\S]+?)\2(?=\s*,\s*\w+=|\s*$|\n|\Z)'
)

JD_LABELED_REGEX = re.compile(
    r'(?i)\b(job_description|jd(?:_text|_content)?)\s*[:=]\s*(["\']?)([\s\S]+?)\2(?=\s*,\s*\w+=|\s*$|\n|\Z)'
)

# Common resume structure header detection (Education, Experience, Skills, Projects)
RESUME_HEADER_REGEX = re.compile(
    r'(?i)\b(curriculum\s+vitae|resume\s+summary|education|work\s+experience|professional\s+experience|technical\s+skills|projects|academic\s+background)\b'
)

# API Key and Secret Patterns (#497, #1501, #2317)
GOOGLE_API_KEY_REGEX = re.compile(r'\bAIza[0-9A-Za-z\-_]{25,}\b')
OPENAI_API_KEY_REGEX = re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9\-_]{16,}\b')
GITHUB_TOKEN_REGEX = re.compile(r'\bgh[pousr]_[A-Za-z0-9]{20,}\b')
URL_API_KEY_REGEX = re.compile(r'([?&](?:key|api_key|token|secret|auth|password|code)=)[^&\s\'"]+', re.IGNORECASE)
HEADER_API_KEY_REGEX = re.compile(r'(?i)(?:x-goog-api-key|x-api-key|x-admin-key|authorization|proxy-authorization|bearer)\s*[:=]\s*[\'"]?([A-Za-z0-9_\-\.]{16,})[\'"]?')
ASSIGNED_API_KEY_REGEX = re.compile(r'(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|password|passwd|client_secret)\s*[:=]\s*[\'"]?([A-Za-z0-9_\-\.]{8,})[\'"]?')

SENSITIVE_HEADER_NAMES = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "x-goog-api-key",
        "x-admin-key",
        "x-auth-token",
        "x-access-token",
        "x-csrf-token",
        "x-session-token",
        "api-key",
    }
)

SENSITIVE_HEADER_LINE_REGEX = re.compile(
    r'(?i)(["\']?(?:Authorization|Proxy-Authorization|Cookie|Set-Cookie|X-Api-Key|X-Goog-Api-Key|X-Admin-Key|X-Auth-Token|X-Access-Token|X-Csrf-Token|X-Session-Token)["\']?\s*[:=]\s*)(["\']?)([^,\r\n}\]]+?)\2(?=\s*(?:,|}|\]|$|\r|\n))'
)

SENSITIVE_QUERY_KEYS = frozenset(
    {"key", "api_key", "apikey", "token", "access_token", "auth", "secret", "password", "code", "signature", "sig"}
)

URL_QUERY_REGEX = re.compile(r'((?:https?://[^\s\'"?#]+|/[A-Za-z0-9_./~-]+)\?)([^\s\'"#]+)')


def get_current_request_id() -> str:
    """
    Retrieves the active request correlation ID.
    Checks Flask request context `g.request_id` or header `X-Request-ID`,
    falling back to context variables or '-' for non-HTTP contexts.
    """
    try:
        from flask import has_request_context, g, request
        if has_request_context():
            req_id = getattr(g, "request_id", None)
            if not req_id and hasattr(request, "headers"):
                req_id = request.headers.get("X-Request-ID")
            if req_id:
                return str(req_id)
    except Exception:
        pass
    active = _CURRENT_REQUEST_ID.get()
    if active and active != "-":
        return active
    try:
        from utils.logger import _request_id_ctx
        alt = _request_id_ctx.get()
        if alt and alt != "-":
            return alt
    except Exception:
        pass
    return "-"


def set_current_request_id(request_id: str) -> None:
    """Sets the active correlation request ID in both contextvars and Flask g."""
    clean_id = str(request_id or "-").strip()
    _CURRENT_REQUEST_ID.set(clean_id)
    try:
        from flask import has_request_context, g
        if has_request_context():
            g.request_id = clean_id
    except Exception:
        pass


def register_sensitive_text(text: Optional[str]) -> None:
    """
    Registers sensitive candidate content (such as raw resume text or job description)
    to ensure it is dynamically scrubbed if accidentally formatted into any log statement.
    """
    if not text or not isinstance(text, str):
        return
    clean = text.strip()
    if len(clean) < 15:
        return

    current_list = list(_ACTIVE_SENSITIVE_TEXTS.get() or [])
    if clean not in current_list:
        current_list.append(clean)
        _ACTIVE_SENSITIVE_TEXTS.set(current_list)

    try:
        from flask import has_request_context, g
        if has_request_context():
            if not hasattr(g, "_sensitive_texts"):
                g._sensitive_texts = []
            if clean not in g._sensitive_texts:
                g._sensitive_texts.append(clean)
    except Exception:
        pass


def clear_sensitive_texts() -> None:
    """Clears registered sensitive texts for the current execution context."""
    _ACTIVE_SENSITIVE_TEXTS.set([])
    try:
        from flask import has_request_context, g
        if has_request_context() and hasattr(g, "_sensitive_texts"):
            g._sensitive_texts = []
    except Exception:
        pass


def format_resume_log_metadata(resume_text: Optional[str]) -> str:
    """Return length/character-count metadata without logging any resume text (#2317)."""
    char_count = len(resume_text or "")
    return f"[REDACTED_RESUME len={char_count} chars={char_count}]"


def sanitize_query_string_for_log(url_or_query: Any) -> str:
    """
    Mask query parameter values in a raw query string or URL before logging (#2317).
    Secret-like keys use `[REDACTED_API_KEY]`; all other parameter values use `[REDACTED]`.
    """
    if url_or_query is None:
        return ""
    raw = str(url_or_query)
    if not raw:
        return ""

    if "?" in raw and ("/" in raw or "://" in raw):
        prefix, query = raw.split("?", 1)
        fragment = ""
        if "#" in query:
            query, frag = query.split("#", 1)
            fragment = f"#{frag}"
        masked_query = sanitize_query_string_for_log(query)
        return f"{prefix}?{masked_query}{fragment}" if masked_query else f"{prefix}{fragment}"

    query_clean = raw.lstrip("?")
    if not query_clean:
        return ""
    pairs = urllib.parse.parse_qsl(query_clean, keep_blank_values=True)
    if not pairs and "=" not in query_clean:
        return "[REDACTED_QUERY]"

    masked_parts: List[str] = []
    for k, _v in pairs:
        if k.strip().lower() in SENSITIVE_QUERY_KEYS:
            masked_parts.append(f"{k}=[REDACTED_API_KEY]")
        else:
            masked_parts.append(f"{k}=[REDACTED]")
    return "&".join(masked_parts)


def sanitize_headers_for_log(headers: Optional[Mapping[str, Any]]) -> Dict[str, str]:
    """
    Mask sensitive request headers (Authorization, Cookie, API keys, CSRF tokens)
    and scrub PII from any remaining header values before logging (#2317).
    """
    if not headers:
        return {}
    sanitized: Dict[str, str] = {}
    for k, v in headers.items():
        key_str = str(k)
        if key_str.strip().lower() in SENSITIVE_HEADER_NAMES:
            sanitized[key_str] = "[REDACTED_HEADER]"
        else:
            sanitized[key_str] = redact_text(str(v))
    return sanitized


def sanitize_request_for_log(req: Any) -> Dict[str, Any]:
    """Build a log-safe summary of an HTTP request with headers and query strings masked."""
    if req is None:
        return {}
    raw_query = ""
    if hasattr(req, "query_string"):
        qs = req.query_string
        raw_query = qs.decode("utf-8", errors="replace") if isinstance(qs, (bytes, bytearray)) else str(qs or "")
    elif hasattr(req, "url"):
        raw_query = str(getattr(req, "url") or "")

    headers = getattr(req, "headers", None)
    return {
        "method": getattr(req, "method", "-"),
        "path": getattr(req, "path", "-"),
        "query": sanitize_query_string_for_log(raw_query),
        "headers": sanitize_headers_for_log(headers if isinstance(headers, Mapping) else dict(headers or {})),
        "request_id": get_current_request_id(),
    }


def redact_text(text: Any) -> str:
    """
    Scrubs sensitive candidate personal details, emails, phone numbers,
    URL query strings, request headers, API keys, and resume/job description
    content from a log message string (#301, #2317).
    Replaces resume content strictly with length and character count metadata.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)

    # 1. Redact emails
    text = EMAIL_REGEX.sub("[REDACTED_EMAIL]", text)

    # 2. Redact phone numbers
    text = PHONE_REGEX.sub("[REDACTED_PHONE]", text)

    # 3. Redact labeled resume content (e.g. resume="...", resume_text: ...)
    def _replace_resume_label(match: re.Match) -> str:
        label = match.group(1)
        content = match.group(3)
        return f"{label}=[REDACTED_RESUME len={len(content)} chars={len(content)}]"

    text = RESUME_LABELED_REGEX.sub(_replace_resume_label, text)

    # 4. Redact labeled job description content (e.g. job_description="...")
    def _replace_jd_label(match: re.Match) -> str:
        label = match.group(1)
        content = match.group(3)
        return f"{label}=[REDACTED_JOB_DESCRIPTION len={len(content)}]"

    text = JD_LABELED_REGEX.sub(_replace_jd_label, text)

    # 5. Redact registered sensitive texts (full text or any 32-char substring chunk)
    registered_texts = list(_ACTIVE_SENSITIVE_TEXTS.get() or [])
    try:
        from flask import has_request_context, g
        if has_request_context() and hasattr(g, "_sensitive_texts"):
            registered_texts.extend(g._sensitive_texts)
    except Exception:
        pass

    for st in registered_texts:
        if not st:
            continue
        marker = f"[REDACTED_SENSITIVE_CONTENT len={len(st)} chars={len(st)}]"
        if st in text:
            text = text.replace(st, marker)
            continue
        if len(st) >= 32:
            sample_window = st[:2000]
            matched_chunk = False
            for start in range(0, max(1, len(sample_window) - 31), 24):
                chunk = sample_window[start : start + 32].strip()
                if len(chunk) >= 24 and chunk in text:
                    matched_chunk = True
                    break
            if matched_chunk:
                return f"[REDACTED_RESUME_CONTENT len={len(st)} chars={len(st)}]"

    # 6. Heuristic resume block redaction for large unstructured blocks
    if len(text) > 80 and len(RESUME_HEADER_REGEX.findall(text)) >= 2:
        text = f"[REDACTED_RESUME_CONTENT len={len(text)} chars={len(text)}]"

    # 7. Mask request headers and URL query strings (#2317)
    def _replace_url_query(match: re.Match) -> str:
        return f"{match.group(1)}{sanitize_query_string_for_log(match.group(2))}"

    text = URL_QUERY_REGEX.sub(_replace_url_query, text)
    text = SENSITIVE_HEADER_LINE_REGEX.sub(r"\1\2[REDACTED_HEADER]\2", text)

    # 8. Redact Google/OpenAI/GitHub API keys, URLs with keys, and secret tokens (#497, #1501)
    text = GOOGLE_API_KEY_REGEX.sub("[REDACTED_API_KEY]", text)
    text = OPENAI_API_KEY_REGEX.sub("[REDACTED_API_KEY]", text)
    text = GITHUB_TOKEN_REGEX.sub("[REDACTED_API_KEY]", text)
    text = URL_API_KEY_REGEX.sub(r"\g<1>[REDACTED_API_KEY]", text)
    text = HEADER_API_KEY_REGEX.sub("[REDACTED_API_KEY]", text)
    text = ASSIGNED_API_KEY_REGEX.sub("[REDACTED_API_KEY]", text)
    try:
        import config
        for cfg_attr in ("GEMINI_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "FLASK_SECRET_KEY", "ADMIN_SECRET_KEY"):
            known_key = str(getattr(config, cfg_attr, "") or "").strip()
            if len(known_key) >= 12 and known_key != "YOUR_GEMINI_API_KEY_HERE":
                text = text.replace(known_key, "[REDACTED_API_KEY]")
    except Exception:
        pass

    return text


class RequestIdFilter(logging.Filter):
    """
    Logging filter that extracts or generates a request ID and attaches
    it as `record.request_id` to every LogRecord for correlation tracing (#301).
    """
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_current_request_id()
        return True


class SensitiveDataRedactionFilter(logging.Filter):
    """
    Logging filter that intercepts all log output and scrubs resume text,
    job description text, emails, phone numbers, API keys, request headers,
    query strings, and exception tracebacks before formatting (#301, #2317).
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            # Redact dict arguments keyed by resume/secret/header/query names before formatting
            if isinstance(record.args, dict):
                sanitized_args: Dict[Any, Any] = {}
                for k, v in record.args.items():
                    key_lower = str(k).lower()
                    if "resume" in key_lower:
                        sanitized_args[k] = format_resume_log_metadata(str(v) if v is not None else "")
                    elif "header" in key_lower and isinstance(v, Mapping):
                        sanitized_args[k] = sanitize_headers_for_log(v)
                    elif "query" in key_lower:
                        sanitized_args[k] = sanitize_query_string_for_log(v)
                    elif any(s in key_lower for s in ("api_key", "secret", "token", "password")):
                        sanitized_args[k] = "[REDACTED_API_KEY]"
                    else:
                        sanitized_args[k] = redact_text(v) if isinstance(v, str) else v
                record.args = sanitized_args
            elif isinstance(record.args, tuple):
                sanitized_tuple = []
                for arg in record.args:
                    if isinstance(arg, Mapping):
                        sanitized_tuple.append(sanitize_headers_for_log(arg))
                    elif isinstance(arg, str):
                        sanitized_tuple.append(redact_text(arg))
                    else:
                        sanitized_tuple.append(arg)
                record.args = tuple(sanitized_tuple)

            # Render message with arguments safely
            raw_msg = record.getMessage()
            clean_msg = redact_text(raw_msg)
            record.msg = clean_msg
            record.args = ()

            # Format and scrub exception tracebacks eagerly so handlers/formatters never emit raw PII/keys
            if record.exc_info:
                formatted_exc = "".join(traceback.format_exception(*record.exc_info)).rstrip("\n")
                record.exc_text = redact_text(formatted_exc)
                record.exc_info = None
            elif record.exc_text:
                record.exc_text = redact_text(record.exc_text)
        except Exception:
            pass
        return True


def install_redaction_filter(
    app: Any = None,
    extra_loggers: Optional[Iterable[logging.Logger]] = None,
) -> int:
    """
    Idempotently install `SensitiveDataRedactionFilter` and `RequestIdFilter` once
    across every active handler on the root logger, Flask app logger, and named
    loggers (#2317). Returns the count of handlers newly instrumented.
    """
    target_loggers: List[logging.Logger] = [logging.getLogger()]
    if app is not None and hasattr(app, "logger"):
        target_loggers.append(app.logger)
    for maybe_logger in logging.Logger.manager.loggerDict.values():
        if isinstance(maybe_logger, logging.Logger):
            target_loggers.append(maybe_logger)
    if extra_loggers:
        target_loggers.extend(extra_loggers)

    seen_handlers: set[int] = set()
    installed_count = 0

    for log_obj in target_loggers:
        for handler in getattr(log_obj, "handlers", ()):
            hid = id(handler)
            if hid in seen_handlers:
                continue
            seen_handlers.add(hid)
            if not any(isinstance(f, RequestIdFilter) for f in handler.filters):
                handler.addFilter(RequestIdFilter())
            if not any(isinstance(f, SensitiveDataRedactionFilter) for f in handler.filters):
                handler.addFilter(SensitiveDataRedactionFilter())
                installed_count += 1

    return installed_count


class StructuredKeyValueFormatter(logging.Formatter):
    """
    Formats log records in structured key=value format (#301):
    timestamp="2026-11-10T12:00:00.000Z" level=INFO request_id="<uuid>" logger="<name>" message="<msg>"
    """
    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        level = record.levelname
        req_id = getattr(record, "request_id", "-")
        logger_name = record.name
        msg = record.getMessage()

        # Sanitize double quotes for key=value format
        escaped_msg = msg.replace('"', '\\"').replace("\n", " ")
        output = f'timestamp="{timestamp}" level={level} request_id="{req_id}" logger="{logger_name}" message="{escaped_msg}"'

        if record.exc_info:
            if not record.exc_text:
                record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            escaped_exc = record.exc_text.replace('"', '\\"').replace("\n", "\\n")
            output += f' exc_info="{escaped_exc}"'

        return output


class StructuredJsonFormatter(logging.Formatter):
    """
    Formats log records as structured, single-line JSON objects (#301).
    """
    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        payload = {
            "timestamp": timestamp,
            "level": record.levelname,
            "request_id": getattr(record, "request_id", "-"),
            "logger": record.name,
            "message": record.getMessage()
        }
        if record.exc_info:
            if not record.exc_text:
                record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            payload["exception"] = record.exc_text

        return json.dumps(payload, ensure_ascii=False)


class StandardTextFormatter(logging.Formatter):
    """
    Human-readable text formatter carrying correlation request ID (#301):
    %(asctime)s [%(levelname)s] [req_id=%(request_id)s] %(name)s: %(message)s
    """
    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s [%(levelname)s] [req_id=%(request_id)s] %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )


def configure_logging(
    app: Any = None,
    log_level: Optional[str] = None,
    log_format: Optional[str] = None
) -> None:
    """
    Configures application-wide logging once with structured formatters,
    request correlation ID filters, and sensitive data redaction (#301).
    Controls log level via LOG_LEVEL environment variable or parameter.
    """
    import config

    # 1. Determine log level
    level_str = (
        log_level
        or os.getenv("LOG_LEVEL")
        or getattr(config, "LOG_LEVEL", "INFO")
    ).upper().strip()

    numeric_level = getattr(logging, level_str, logging.INFO)

    # 2. Determine formatter style
    format_style = (
        log_format
        or os.getenv("LOG_FORMAT")
        or getattr(config, "LOG_FORMAT", "key_value")
    ).lower().strip()

    if format_style in ("json", "structured_json"):
        formatter = StructuredJsonFormatter()
    elif format_style in ("text", "plain", "standard"):
        formatter = StandardTextFormatter()
    else:
        # Default: key=value structured formatter
        formatter = StructuredKeyValueFormatter()

    # 3. Setup console handler with filters
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(numeric_level)
    handler.setFormatter(formatter)
    handler.addFilter(RequestIdFilter())
    handler.addFilter(SensitiveDataRedactionFilter())

    # 4. Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)

    # Clear existing StreamHandlers to avoid duplicate log emissions
    for existing_h in list(root_logger.handlers):
        if isinstance(existing_h, logging.StreamHandler):
            root_logger.removeHandler(existing_h)

    root_logger.addHandler(handler)

    # 5. Configure Flask app logger if provided
    if app is not None:
        app.logger.setLevel(numeric_level)
        for h in list(app.logger.handlers):
            app.logger.removeHandler(h)
        app.logger.addHandler(handler)

    # 6. Guarantee the redaction filter is installed once on all active handlers (#2317)
    install_redaction_filter(app=app)


# Ensure default handlers present at module import receive the redaction filter once
install_redaction_filter()
