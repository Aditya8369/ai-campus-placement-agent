"""Export interview transcript segments as WebVTT (.vtt)."""

from __future__ import annotations

from typing import Dict, List


def _fmt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"


def export_to_webvtt(segments: List[Dict[str, object]]) -> str:
    """Convert [{start, end, text}] segments into a WebVTT string."""
    lines = ["WEBVTT", ""]
    for idx, seg in enumerate(segments, start=1):
        start = _fmt_ts(float(seg.get("start", 0.0)))
        end = _fmt_ts(float(seg.get("end", 0.0)))
        text = str(seg.get("text", "")).strip()
        lines.extend([str(idx), f"{start} --> {end}", text, ""])
    return "\n".join(lines).rstrip() + "\n"
