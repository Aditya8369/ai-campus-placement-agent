import re
from datetime import datetime, timezone
from typing import Any, Dict, List

SECONDS_PER_DAY = 86400
DAYS_PER_YEAR = 365

REFERENCE_LATENCY_CONSTANTS: List[Dict[str, str]] = [
    {
        "tier": "L1 CPU Cache Reference",
        "latency": "~1 ns",
        "relative_scale": "1x (Baseline)",
        "interview_note": "In-register / L1 cache hit; ~100 million ops per 100ms.",
    },
    {
        "tier": "Main Memory (RAM) Reference",
        "latency": "~100 ns",
        "relative_scale": "100x L1",
        "interview_note": "In-process hash-map / local memory lookup without network serialization.",
    },
    {
        "tier": "In-Memory Cache (Redis / Memcached, Same AZ)",
        "latency": "~0.5 – 1 ms",
        "relative_scale": "10,000x RAM",
        "interview_note": "Single network hop + TCP/RESP serialization; handles ~50k–100k ops/sec per node.",
    },
    {
        "tier": "NVMe SSD Random 4KB Read",
        "latency": "~100 – 150 µs (0.15 ms)",
        "relative_scale": "1,500x RAM",
        "interview_note": "Local B+Tree / LSM-tree page read; ~30x–50x faster than spinning HDD (~10 ms).",
    },
    {
        "tier": "Cross-Region Network Round-Trip (US-West <-> Europe / Asia)",
        "latency": "~100 – 150 ms",
        "relative_scale": "150x Redis",
        "interview_note": "Speed-of-light fiber constraint; motivates CDN edge caching and multi-region read replicas.",
    },
]


class CapacityEstimatorError(Exception):
    """Raised when system design capacity parameters fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_bounded_float(
    raw: Any,
    label: str,
    low: float,
    high: float,
    default: float,
) -> float:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise CapacityEstimatorError(f"{label} must be a valid number.") from exc
    if not (low <= val <= high):
        raise CapacityEstimatorError(f"{label} must be between {low} and {high}.")
    return val


def format_human_bytes(num_bytes: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    val = max(0.0, float(num_bytes))
    idx = 0
    while val >= 1000.0 and idx < len(units) - 1:
        val /= 1000.0
        idx += 1
    return f"{val:,.2f} {units[idx]}"


def format_bandwidth_bps(bytes_per_sec: float) -> str:
    units = ["B/s", "KB/s", "MB/s", "GB/s"]
    val = max(0.0, float(bytes_per_sec))
    idx = 0
    while val >= 1000.0 and idx < len(units) - 1:
        val /= 1000.0
        idx += 1
    return f"{val:,.2f} {units[idx]}"


def calculate_system_capacity(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Computes back-of-the-envelope capacity estimates for system design interviews:
      - Average & Peak Write QPS and Read QPS (using 86,400 seconds/day)
      - Average & Peak Ingress (Write) and Egress (Read) Bandwidth
      - Daily, 1-Year, and 5-Year Storage Footprint (Metadata + Media * Replication Factor)
      - 80/20 Pareto Hot-Set Cache RAM Sizing (20% of daily read working set)
    """
    if not isinstance(payload, dict):
        raise CapacityEstimatorError("Invalid capacity estimator payload.")

    system_name = str(payload.get("system_name") or "Distributed Web Service").strip()[:120]
    dau_millions = _parse_bounded_float(
        payload.get("dau_millions"), "Daily Active Users (Millions)", 0.001, 5000.0, 10.0
    )
    writes_per_user_per_day = _parse_bounded_float(
        payload.get("writes_per_user_per_day"), "Writes per User per Day", 0.01, 10000.0, 2.0
    )
    read_to_write_ratio = _parse_bounded_float(
        payload.get("read_to_write_ratio"), "Read-to-Write Ratio", 0.1, 10000.0, 50.0
    )
    peak_multiplier = _parse_bounded_float(
        payload.get("peak_multiplier"), "Peak Traffic Multiplier", 1.0, 20.0, 3.0
    )
    metadata_payload_kb = _parse_bounded_float(
        payload.get("metadata_payload_kb"), "Metadata Record Size (KB)", 0.05, 10240.0, 1.5
    )
    media_attachment_mb = _parse_bounded_float(
        payload.get("media_attachment_mb"), "Avg Media Attachment per Write (MB)", 0.0, 500.0, 0.0
    )
    replication_factor = int(
        round(
            _parse_bounded_float(
                payload.get("replication_factor"), "Storage Replication Factor", 1.0, 10.0, 3.0
            )
        )
    )
    cache_hot_percent = _parse_bounded_float(
        payload.get("cache_hot_percent"), "80/20 Hot Cache Percentage (%)", 1.0, 100.0, 20.0
    )

    total_dau = dau_millions * 1_000_000.0
    daily_writes = total_dau * writes_per_user_per_day
    daily_reads = daily_writes * read_to_write_ratio

    avg_write_qps = round(daily_writes / SECONDS_PER_DAY, 2)
    peak_write_qps = round(avg_write_qps * peak_multiplier, 2)

    avg_read_qps = round(daily_reads / SECONDS_PER_DAY, 2)
    peak_read_qps = round(avg_read_qps * peak_multiplier, 2)

    total_avg_qps = round(avg_write_qps + avg_read_qps, 2)
    total_peak_qps = round(peak_write_qps + peak_read_qps, 2)

    # Bytes per write & read
    bytes_per_write = (metadata_payload_kb * 1000.0) + (media_attachment_mb * 1_000_000.0)
    bytes_per_read = bytes_per_write

    avg_write_bps = avg_write_qps * bytes_per_write
    peak_write_bps = peak_write_qps * bytes_per_write
    avg_read_bps = avg_read_qps * bytes_per_read
    peak_read_bps = peak_read_qps * bytes_per_read

    # Storage footprint (raw vs replicated across 5 years)
    daily_raw_storage_bytes = daily_writes * bytes_per_write
    daily_replicated_bytes = daily_raw_storage_bytes * replication_factor
    five_year_raw_bytes = daily_raw_storage_bytes * DAYS_PER_YEAR * 5
    five_year_replicated_bytes = daily_replicated_bytes * DAYS_PER_YEAR * 5

    # 80/20 Cache RAM sizing: cache `cache_hot_percent`% of daily unique read working set
    # Deduplicate reads by assuming ~35% unique hot objects among daily reads, or fallback to daily writes
    effective_daily_working_set_bytes = max(
        daily_raw_storage_bytes,
        (daily_reads * (metadata_payload_kb * 1000.0)) * 0.35,
    )
    recommended_cache_ram_bytes = effective_daily_working_set_bytes * (cache_hot_percent / 100.0)

    result = {
        "system_name": system_name,
        "inputs": {
            "dau_millions": dau_millions,
            "writes_per_user_per_day": writes_per_user_per_day,
            "read_to_write_ratio": read_to_write_ratio,
            "peak_multiplier": peak_multiplier,
            "metadata_payload_kb": metadata_payload_kb,
            "media_attachment_mb": media_attachment_mb,
            "replication_factor": replication_factor,
            "cache_hot_percent": cache_hot_percent,
        },
        "qps": {
            "daily_writes": int(round(daily_writes)),
            "daily_reads": int(round(daily_reads)),
            "avg_write_qps": avg_write_qps,
            "peak_write_qps": peak_write_qps,
            "avg_read_qps": avg_read_qps,
            "peak_read_qps": peak_read_qps,
            "total_avg_qps": total_avg_qps,
            "total_peak_qps": total_peak_qps,
        },
        "bandwidth": {
            "avg_write_bandwidth": format_bandwidth_bps(avg_write_bps),
            "peak_write_bandwidth": format_bandwidth_bps(peak_write_bps),
            "avg_read_bandwidth": format_bandwidth_bps(avg_read_bps),
            "peak_read_bandwidth": format_bandwidth_bps(peak_read_bps),
        },
        "storage": {
            "daily_raw": format_human_bytes(daily_raw_storage_bytes),
            "daily_replicated": format_human_bytes(daily_replicated_bytes),
            "five_year_raw": format_human_bytes(five_year_raw_bytes),
            "five_year_replicated": format_human_bytes(five_year_replicated_bytes),
            "five_year_replicated_bytes": round(five_year_replicated_bytes, 2),
        },
        "cache": {
            "hot_set_pct": cache_hot_percent,
            "recommended_cache_ram": format_human_bytes(recommended_cache_ram_bytes),
            "recommended_cache_ram_bytes": round(recommended_cache_ram_bytes, 2),
        },
        "latency_constants": REFERENCE_LATENCY_CONSTANTS,
    }
    result["markdown_report"] = render_capacity_estimate_markdown(result)
    return result


def render_capacity_estimate_markdown(estimate: Dict[str, Any]) -> str:
    inp = estimate["inputs"]
    q = estimate["qps"]
    bw = estimate["bandwidth"]
    st = estimate["storage"]
    ca = estimate["cache"]

    lines: List[str] = [
        f"# System Design Back-of-the-Envelope Capacity Estimate — {estimate['system_name']}",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Scale Assumptions:** {inp['dau_millions']}M DAU | {inp['writes_per_user_per_day']} writes/user/day | {inp['read_to_write_ratio']}:1 Read:Write | {inp['peak_multiplier']}x Peak | {inp['replication_factor']}x Replication",
        "",
        "## 1. Traffic & QPS Breakdown (86,400 sec/day)",
        "",
        "| Metric | Average | Peak ({0}x) |".format(inp["peak_multiplier"]),
        "| :--- | ---: | ---: |",
        f"| **Write QPS** | {q['avg_write_qps']:,.2f} req/s | {q['peak_write_qps']:,.2f} req/s |",
        f"| **Read QPS** | {q['avg_read_qps']:,.2f} req/s | {q['peak_read_qps']:,.2f} req/s |",
        f"| **Combined QPS** | **{q['total_avg_qps']:,.2f} req/s** | **{q['total_peak_qps']:,.2f} req/s** |",
        "",
        "## 2. Network Bandwidth, 5-Year Storage & 80/20 Cache Sizing",
        "",
        f"- **Ingress (Write) Bandwidth:** {bw['avg_write_bandwidth']} avg | **{bw['peak_write_bandwidth']}** peak",
        f"- **Egress (Read) Bandwidth:** {bw['avg_read_bandwidth']} avg | **{bw['peak_read_bandwidth']}** peak",
        f"- **Daily Storage Growth:** {st['daily_raw']} raw ({st['daily_replicated']} with {inp['replication_factor']}x replication)",
        f"- **5-Year Storage Footprint:** {st['five_year_raw']} raw | **{st['five_year_replicated']}** replicated",
        f"- **80/20 Cache RAM Sizing ({ca['hot_set_pct']}% hot set):** **{ca['recommended_cache_ram']}** across Redis/Memcached cluster",
        "",
        "## 3. Reference Latency Constants for Interview Justification",
        "",
        "| Storage / Network Tier | Typical Latency | Relative Scale | Interview Note |",
        "| :--- | :--- | :--- | :--- |",
    ]

    for row in estimate.get("latency_constants", []):
        lines.append(
            f"| {row['tier']} | `{row['latency']}` | {row['relative_scale']} | {row['interview_note']} |"
        )

    lines.append("")
    return "\n".join(lines)
