"""
Accessible Inline Chart Data Download Subsystem (utils/accessible_chart_downloader.py)
======================================================================================
Transforms visual charts (e.g. preparation dashboards, batch analytics, coding
performance, and ATS score distributions) into accessible plain-text tables
and downloadable CSV spreadsheets for screen readers and offline accessibility (Issue #829).
"""

import csv
import io
from typing import Dict, Any, List, Optional


def convert_chart_to_accessible_formats(
    chart_id: str,
    chart_title: str,
    headers: List[str],
    rows: List[List[Any]],
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Converts chart data into an accessible HTML table structure and raw CSV string.
    """
    if not chart_id or not headers:
        return {"success": False, "error": "chart_id and headers are required"}

    # 1. Generate CSV stream
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    for r in (rows or []):
        writer.writerow(r)
    csv_content = output.getvalue()

    # 2. Generate accessible textual table description
    text_summary_lines = [f"{chart_title}: Table Summary"]
    if description:
        text_summary_lines.append(description)
    text_summary_lines.append(" | ".join(headers))
    text_summary_lines.append("-" * 40)
    for r in (rows or []):
        text_summary_lines.append(" | ".join(str(item) for item in r))

    text_table = "\n".join(text_summary_lines)

    return {
        "success": True,
        "chart_id": chart_id,
        "chart_title": chart_title,
        "total_rows": len(rows),
        "headers": headers,
        "accessible_text_table": text_table,
        "csv_content": csv_content,
        "download_filename": f"{chart_id}_data.csv",
    }
