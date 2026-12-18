"""Privacy-safe aggregated startup metrics dashboard helpers."""

from __future__ import annotations

from typing import Any, Dict, List


def build_startup_metrics_summary(
    cold_start_ms_samples: List[float],
    total_requests: int,
    error_count: int,
) -> Dict[str, Any]:
    """Compute anonymized startup latency and error-rate metrics without PII."""
    samples = [float(x) for x in (cold_start_ms_samples or []) if float(x) >= 0]
    avg_ms = round(sum(samples) / len(samples), 1) if samples else 0.0
    max_ms = round(max(samples), 1) if samples else 0.0
    req = max(0, int(total_requests))
    errs = max(0, int(error_count))
    err_rate = round((errs / req) * 100.0, 2) if req > 0 else 0.0
    return {
        "sample_count": len(samples),
        "avg_cold_start_ms": avg_ms,
        "max_cold_start_ms": max_ms,
        "total_requests": req,
        "error_rate_percent": err_rate,
        "contains_pii": False,
    }
