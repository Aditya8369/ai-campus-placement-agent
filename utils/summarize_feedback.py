import argparse
import json
import sqlite3
from collections import Counter
from typing import Any, Dict, List, Optional

from config import Config
from utils.section_feedback import ALLOWED_FEEDBACK_SECTIONS, get_feedback_db_connection


def summarize_section_feedback(
    prompt_version: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Aggregates anonymous thumbs-up / thumbs-down ratings per report section.
    Optionally filters by a specific `prompt_version`.
    """
    conn: sqlite3.Connection = get_feedback_db_connection(db_path)
    try:
        if prompt_version:
            rows = conn.execute(
                """
                SELECT section_name, rating, prompt_version, reason
                FROM section_feedback
                WHERE prompt_version = ?
                ORDER BY id ASC
                """,
                (prompt_version.strip(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT section_name, rating, prompt_version, reason
                FROM section_feedback
                ORDER BY id ASC
                """
            ).fetchall()
    finally:
        conn.close()

    grouped: Dict[str, Dict[str, Any]] = {
        sec: {
            "section_name": sec,
            "total": 0,
            "thumbs_up": 0,
            "thumbs_down": 0,
            "approval_rate_pct": 0.0,
            "by_prompt_version": {},
            "recent_reasons": [],
        }
        for sec in sorted(ALLOWED_FEEDBACK_SECTIONS)
    }

    for row in rows:
        sec = row["section_name"]
        bucket = grouped.setdefault(
            sec,
            {
                "section_name": sec,
                "total": 0,
                "thumbs_up": 0,
                "thumbs_down": 0,
                "approval_rate_pct": 0.0,
                "by_prompt_version": {},
                "recent_reasons": [],
            },
        )
        bucket["total"] += 1
        if row["rating"] == "up":
            bucket["thumbs_up"] += 1
        elif row["rating"] == "down":
            bucket["thumbs_down"] += 1

        ver = row["prompt_version"]
        ver_stats = bucket["by_prompt_version"].setdefault(ver, {"up": 0, "down": 0})
        if row["rating"] in ("up", "down"):
            ver_stats[row["rating"]] += 1

        reason = (row["reason"] or "").strip()
        if reason:
            bucket["recent_reasons"].append(reason)

    total_up = 0
    total_down = 0
    for sec, bucket in grouped.items():
        total = bucket["total"]
        up = bucket["thumbs_up"]
        down = bucket["thumbs_down"]
        total_up += up
        total_down += down
        bucket["approval_rate_pct"] = round((up / total) * 100.0, 1) if total > 0 else 0.0
        # Deduplicate most frequent reasons (up to 5)
        reason_counts = Counter(bucket["recent_reasons"])
        bucket["recent_reasons"] = [r for r, _ in reason_counts.most_common(5)]

    overall_total = total_up + total_down
    return {
        "filter_prompt_version": prompt_version or "all",
        "overall": {
            "total": overall_total,
            "thumbs_up": total_up,
            "thumbs_down": total_down,
            "approval_rate_pct": round((total_up / overall_total) * 100.0, 1)
            if overall_total > 0
            else 0.0,
        },
        "sections": grouped,
    }


def format_summary_table(summary: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"Section Feedback Summary (Prompt Version: {summary['filter_prompt_version']})",
        "-" * 74,
        f"{'Section':<24} {'Total':>7} {'Up':>7} {'Down':>7} {'Approval':>10}",
        "-" * 74,
    ]
    for sec_name, stats in summary["sections"].items():
        lines.append(
            f"{sec_name:<24} {stats['total']:>7} {stats['thumbs_up']:>7} "
            f"{stats['thumbs_down']:>7} {stats['approval_rate_pct']:>9.1f}%"
        )
    lines.append("-" * 74)
    ov = summary["overall"]
    lines.append(
        f"{'OVERALL':<24} {ov['total']:>7} {ov['thumbs_up']:>7} "
        f"{ov['thumbs_down']:>7} {ov['approval_rate_pct']:>9.1f}%"
    )
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarize anonymous thumbs-up/down ratings per report section."
    )
    parser.add_argument(
        "--prompt-version",
        default=None,
        help="Optional prompt version filter (e.g., 2026.12.1).",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Optional SQLite database path override.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output summary as formatted JSON instead of an ASCII table.",
    )
    args = parser.parse_args(argv)

    summary = summarize_section_feedback(
        prompt_version=args.prompt_version,
        db_path=args.db_path or Config.DATABASE_PATH,
    )
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(format_summary_table(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
