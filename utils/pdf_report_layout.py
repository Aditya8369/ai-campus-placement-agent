"""PDF report pagination and multi-page table layout helpers.

Provides CSS print/PDF rules that keep headings with their following content,
avoid splitting table rows awkwardly across pages, and repeat table headers
(`thead { display: table-header-group; }`) when tables span multiple pages.
"""

from __future__ import annotations

from typing import List, Sequence


PDF_PAGINATION_CSS = """
@media print {
  h1, h2, h3, h4 {
    break-after: avoid-page;
    page-break-after: avoid;
  }
  .report-section {
    break-inside: avoid-page;
  }
  table.report-table {
    width: 100%;
    border-collapse: collapse;
    break-inside: auto;
  }
  table.report-table thead {
    display: table-header-group;
  }
  table.report-table tr {
    break-inside: avoid;
    page-break-inside: avoid;
  }
}
""".strip()


def paginate_table_rows(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    rows_per_page: int = 20,
) -> List[Dict[str, object]]:
    """Split a long table into page chunks, repeating headers on each page."""
    safe_limit = max(1, int(rows_per_page))
    row_list = [list(r) for r in (rows or [])]
    if not row_list:
        return [{"page": 1, "headers": list(headers), "rows": []}]

    pages: List[Dict[str, object]] = []
    for idx in range(0, len(row_list), safe_limit):
        pages.append(
            {
                "page": (idx // safe_limit) + 1,
                "headers": list(headers),
                "rows": row_list[idx : idx + safe_limit],
            }
        )
    return pages
