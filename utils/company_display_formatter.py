"""
Company Display Name Formatter (utils/company_display_formatter.py)
===================================================================
Normalizes and safely truncates/wraps long company names for mobile cards,
badges, and comparison tables while preserving the full name in `title`
and `aria-label` attributes (#1604).
"""

from typing import Dict


def format_company_display(
    company_name: str,
    max_mobile_chars: int = 28,
) -> Dict[str, str]:
    """
    Returns `full_name`, `mobile_label` (ellipsized if longer than
    `max_mobile_chars`), and `css_classes` for safe responsive rendering.
    """
    clean = " ".join((company_name or "").split()).strip()
    if not clean:
        return {
            "full_name": "Unknown Company",
            "mobile_label": "Unknown Company",
            "is_truncated": "false",
            "css_classes": "company-name-cell",
        }

    if len(clean) <= max_mobile_chars:
        return {
            "full_name": clean,
            "mobile_label": clean,
            "is_truncated": "false",
            "css_classes": "company-name-cell",
        }

    short = clean[: max(1, max_mobile_chars - 1)].rstrip() + "…"
    return {
        "full_name": clean,
        "mobile_label": short,
        "is_truncated": "true",
        "css_classes": "company-name-cell company-name-truncate",
    }
