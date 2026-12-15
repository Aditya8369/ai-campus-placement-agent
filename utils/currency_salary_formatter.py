"""Consistent currency-aware salary formatting and parsing utilities.

Formats monetary values with locale-appropriate grouping (e.g., Indian numbering
for INR, standard 3-digit grouping for USD/EUR/GBP) and always includes the
currency symbol and ISO code without mutating the underlying numeric value.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Tuple


CURRENCY_CONFIG: Dict[str, Tuple[str, str]] = {
    "INR": ("₹", "INR"),
    "USD": ("$", "USD"),
    "EUR": ("€", "EUR"),
    "GBP": ("£", "GBP"),
    "SGD": ("S$", "SGD"),
}


def _format_indian_grouping(integer_part: int) -> str:
    """Format an integer using Indian 2,2,3 digit grouping (e.g., 12,50,000)."""
    s = str(abs(integer_part))
    if len(s) <= 3:
        return s
    last_three = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return ",".join(reversed(groups)) + "," + last_three


def format_salary(
    amount: float,
    currency: str = "INR",
    include_code: bool = True,
    decimals: int = 0,
) -> str:
    """Format a numeric salary consistently for the selected currency."""
    code = (currency or "INR").strip().upper()
    symbol, iso_code = CURRENCY_CONFIG.get(code, ("", code))

    negative = amount < 0
    abs_val = abs(float(amount))
    rounded = round(abs_val, decimals)

    int_part = int(rounded)
    if code == "INR":
        grouped_int = _format_indian_grouping(int_part)
    else:
        grouped_int = f"{int_part:,}"

    if decimals > 0:
        frac = f"{rounded:.{decimals}f}".split(".")[1]
        num_str = f"{grouped_int}.{frac}"
    else:
        num_str = grouped_int

    sign = "-" if negative else ""
    prefix = f"{sign}{symbol}" if symbol else f"{sign}"
    suffix = f" {iso_code}" if include_code else ""
    return f"{prefix}{num_str}{suffix}".strip()


def parse_salary_input(raw_value: str) -> float:
    """Parse a formatted salary string back into a clean float without ambiguity."""
    if raw_value is None:
        raise ValueError("Salary value cannot be None.")
    cleaned = re.sub(r"[^\d.\-]", "", str(raw_value).strip())
    if not cleaned or cleaned in ("-", ".", "-."):
        raise ValueError(f"Could not parse numeric salary from '{raw_value}'.")
    return float(cleaned)
