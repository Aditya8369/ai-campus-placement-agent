"""Startup environment & configuration validator with secret-safe status reporting."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import os
from typing import Any, Dict, List, Mapping, Optional, Tuple

logger = logging.getLogger(__name__)

VALID_AI_PROVIDERS = frozenset({"gemini", "ollama", "mock", "fake", "stub", "deterministic", "none"})
_PLACEHOLDER_PREFIXES = ("your-", "change-this", "replace-me", "placeholder")


class StartupConfigError(RuntimeError):
    """Raised when required startup configuration is missing or invalid."""


@dataclass(frozen=True)
class SettingSpec:
    name: str
    required: bool
    is_secret: bool = False
    kind: str = "str"  # "str", "int", "float", "provider"
    default: Optional[str] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    description: str = ""


SETTING_SPECS: Tuple[SettingSpec, ...] = (
    SettingSpec(
        name="FLASK_SECRET_KEY",
        required=True,
        is_secret=True,
        kind="str",
        default=None,
        description="Flask session signing secret (required in production).",
    ),
    SettingSpec(
        name="AI_PROVIDER",
        required=True,
        is_secret=False,
        kind="provider",
        default="gemini",
        description="AI provider backend (gemini, ollama, stub, fake, mock, none).",
    ),
    SettingSpec(
        name="GEMINI_API_KEY",
        required=False,
        is_secret=True,
        kind="str",
        default="",
        description="Google Gemini API key; if missing, AI features are disabled with a banner.",
    ),
    SettingSpec(
        name="MAX_UPLOAD_SIZE_MB",
        required=False,
        is_secret=False,
        kind="int",
        default="5",
        min_value=1,
        max_value=100,
        description="Maximum allowed resume upload size in megabytes.",
    ),
    SettingSpec(
        name="GEMINI_REQUEST_TIMEOUT",
        required=False,
        is_secret=False,
        kind="float",
        default="30.0",
        min_value=1.0,
        max_value=300.0,
        description="Timeout in seconds for AI provider requests.",
    ),
    SettingSpec(
        name="GEMINI_RETRY_ATTEMPTS",
        required=False,
        is_secret=False,
        kind="int",
        default="3",
        min_value=0,
        max_value=10,
        description="Retry attempts for transient AI provider errors.",
    ),
    SettingSpec(
        name="MIN_PDF_TEXT_CHARS",
        required=False,
        is_secret=False,
        kind="int",
        default="100",
        min_value=0,
        max_value=10000,
        description="Minimum extracted PDF text characters before flagging scanned PDFs.",
    ),
    SettingSpec(
        name="ANALYSIS_CACHE_TTL_HOURS",
        required=False,
        is_secret=False,
        kind="int",
        default="24",
        min_value=1,
        max_value=720,
        description="Cache lifetime in hours for identical resume analyses.",
    ),
    SettingSpec(
        name="SMTP_PASSWORD",
        required=False,
        is_secret=True,
        kind="str",
        default="",
        description="Optional SMTP password for email notifications.",
    ),
    SettingSpec(
        name="SENTRY_DSN",
        required=False,
        is_secret=True,
        kind="str",
        default="",
        description="Optional Sentry DSN for error monitoring.",
    ),
)


def _is_placeholder(val: str) -> bool:
    low = val.strip().lower()
    return any(low.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def validate_startup_config(
    environ: Optional[Mapping[str, str]] = None,
    *,
    strict_required: Optional[bool] = None,
    raise_on_error: bool = True,
) -> Dict[str, Any]:
    """
    Validate required and optional startup settings.

    - Secrets are never included in returned display strings or tables.
    - Fails fast with ``StartupConfigError`` when required settings are missing
      or numeric/provider settings are malformed.
    - Disables AI features with a user-facing banner when only optional AI keys
      are missing.
    """
    env = os.environ if environ is None else environ
    is_prod = str(env.get("FLASK_ENV", "")).strip().lower() == "production" and env.get("VERCEL") != "1"
    enforce_required_secret = is_prod if strict_required is None else strict_required

    rows: List[Dict[str, str]] = []
    errors: List[str] = []
    warnings: List[str] = []
    parsed_values: Dict[str, Any] = {}

    for spec in SETTING_SPECS:
        raw = env.get(spec.name)
        if spec.name == "FLASK_SECRET_KEY" and raw is None:
            raw = env.get("SECRET_KEY")

        raw_str = str(raw).strip() if raw is not None else ""
        used_default = False

        if not raw_str:
            if spec.name == "FLASK_SECRET_KEY":
                if enforce_required_secret:
                    rows.append({
                        "name": spec.name,
                        "level": "required",
                        "status": "missing",
                        "display_value": "(not set)",
                    })
                    errors.append(f"{spec.name} is required in production. Set it in your .env file.")
                    continue
                raw_str = "dev-secret-key"
                used_default = True
            elif spec.default is not None and spec.default != "":
                raw_str = spec.default
                used_default = True
            else:
                rows.append({
                    "name": spec.name,
                    "level": "required" if spec.required else "optional",
                    "status": "missing",
                    "display_value": "(not set)",
                })
                if spec.required:
                    errors.append(f"{spec.name} is missing.")
                continue

        if spec.is_secret and _is_placeholder(raw_str):
            rows.append({
                "name": spec.name,
                "level": "required" if spec.required else "optional",
                "status": "missing",
                "display_value": "(placeholder)",
            })
            if spec.required and enforce_required_secret:
                errors.append(f"{spec.name} is set to a placeholder value. Provide a real secret.")
            continue

        # Validate non-secret types
        if spec.kind == "provider":
            norm_provider = raw_str.lower()
            if norm_provider not in VALID_AI_PROVIDERS:
                rows.append({
                    "name": spec.name,
                    "level": "required",
                    "status": "invalid",
                    "display_value": f"{raw_str} (expected one of: {', '.join(sorted(VALID_AI_PROVIDERS))})",
                })
                errors.append(
                    f"{spec.name}='{raw_str}' is invalid. Must be one of: {', '.join(sorted(VALID_AI_PROVIDERS))}."
                )
                continue
            parsed_values[spec.name] = norm_provider
            rows.append({
                "name": spec.name,
                "level": "required",
                "status": "default" if used_default else "set",
                "display_value": norm_provider,
            })
        elif spec.kind in ("int", "float"):
            try:
                num_val: Any = int(raw_str) if spec.kind == "int" else float(raw_str)
            except ValueError:
                rows.append({
                    "name": spec.name,
                    "level": "required" if spec.required else "optional",
                    "status": "invalid",
                    "display_value": f"{raw_str} (expected {spec.kind})",
                })
                errors.append(f"{spec.name}='{raw_str}' is not a valid {spec.kind}.")
                continue

            if (spec.min_value is not None and num_val < spec.min_value) or (
                spec.max_value is not None and num_val > spec.max_value
            ):
                rows.append({
                    "name": spec.name,
                    "level": "required" if spec.required else "optional",
                    "status": "invalid",
                    "display_value": f"{num_val} (allowed: {spec.min_value}..{spec.max_value})",
                })
                errors.append(
                    f"{spec.name}={num_val} is out of range ({spec.min_value}..{spec.max_value})."
                )
                continue

            parsed_values[spec.name] = num_val
            rows.append({
                "name": spec.name,
                "level": "required" if spec.required else "optional",
                "status": "default" if used_default else "set",
                "display_value": str(num_val),
            })
        else:
            parsed_values[spec.name] = raw_str
            display = "*** (redacted)" if spec.is_secret else raw_str
            rows.append({
                "name": spec.name,
                "level": "required" if spec.required else "optional",
                "status": "default" if used_default else "set",
                "display_value": display,
            })

    provider = parsed_values.get("AI_PROVIDER", "gemini")
    gemini_key_present = any(
        r["name"] == "GEMINI_API_KEY" and r["status"] in ("set", "default")
        for r in rows
    )

    ai_features_enabled = True
    ai_disabled_banner: Optional[str] = None
    if provider == "none":
        ai_features_enabled = False
        ai_disabled_banner = "AI features are disabled (AI_PROVIDER=none). Deterministic tools and demo mode remain available."
        warnings.append(ai_disabled_banner)
    elif provider == "gemini" and not gemini_key_present:
        ai_features_enabled = False
        ai_disabled_banner = (
            "GEMINI_API_KEY is not configured. AI-powered resume analysis is disabled; "
            "sample demo mode and deterministic checks remain available."
        )
        warnings.append(ai_disabled_banner)

    report: Dict[str, Any] = {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "ai_features_enabled": ai_features_enabled,
        "ai_disabled_banner": ai_disabled_banner,
        "rows": rows,
        "values": parsed_values,
    }
    report["table"] = format_config_status_table(report)

    if errors and raise_on_error:
        raise StartupConfigError(
            "Startup configuration check failed:\n- " + "\n- ".join(errors)
        )

    return report


def format_config_status_table(report: Dict[str, Any]) -> str:
    """Format a compact, secret-free startup configuration status table."""
    rows = report.get("rows") or []
    headers = ("Setting", "Level", "Status", "Value / Note")
    col_widths = [
        max(len(headers[0]), *(len(r["name"]) for r in rows)) if rows else len(headers[0]),
        max(len(headers[1]), *(len(r["level"]) for r in rows)) if rows else len(headers[1]),
        max(len(headers[2]), *(len(r["status"]) for r in rows)) if rows else len(headers[2]),
        max(len(headers[3]), *(len(r["display_value"]) for r in rows)) if rows else len(headers[3]),
    ]

    def _fmt(cols: Tuple[str, str, str, str]) -> str:
        return " | ".join(col.ljust(w) for col, w in zip(cols, col_widths))

    sep = "-+-".join("-" * w for w in col_widths)
    lines = [_fmt(headers), sep]
    for r in rows:
        lines.append(_fmt((r["name"], r["level"], r["status"], r["display_value"])))
    return "\n".join(lines)


def print_startup_config_table(
    report: Dict[str, Any],
    logger_obj: Optional[logging.Logger] = None,
) -> str:
    """Print and log the secret-free startup configuration table."""
    table = report.get("table") or format_config_status_table(report)
    print(table)
    (logger_obj or logger).info("Startup configuration check:\n%s", table)
    if report.get("ai_disabled_banner"):
        (logger_obj or logger).warning("%s", report["ai_disabled_banner"])
    return table
