"""Virtual-memory and TLB effective access time calculator."""

from __future__ import annotations


def calculate_emat(hit_rate: float, tlb_time_ns: float, mem_time_ns: float) -> float:
    """Calculate Effective Memory Access Time (EMAT) in nanoseconds."""
    if not 0.0 <= hit_rate <= 1.0:
        raise ValueError("hit_rate must be between 0 and 1.")
    hit_cost = tlb_time_ns + mem_time_ns
    miss_cost = tlb_time_ns + 2 * mem_time_ns
    return round(hit_rate * hit_cost + (1.0 - hit_rate) * miss_cost, 3)
