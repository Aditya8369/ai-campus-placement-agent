"""Binary representation and two's complement practice helpers."""

from __future__ import annotations

from typing import Dict


def describe_integer(value: int, *, bits: int = 8) -> Dict[str, str]:
    """Return binary, hex, and two's complement representations for an integer."""
    mask = (1 << bits) - 1
    twos = format(value & mask, f"0{bits}b")
    return {
        "decimal": str(value),
        "hex": hex(value & mask),
        "twos_complement": twos,
    }
