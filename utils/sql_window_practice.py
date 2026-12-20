"""SQL window-function practice questions."""

from __future__ import annotations

from typing import Dict, List

QUESTIONS: List[Dict[str, str]] = [
    {"id": "top-n", "function": "ROW_NUMBER()", "prompt": "Return the highest-paid employee per department."},
    {"id": "dense-rank", "function": "DENSE_RANK()", "prompt": "Rank salaries without gaps when ties occur."},
    {"id": "prev-row", "function": "LAG()", "prompt": "Compare each month's revenue with the previous month."},
]


def get_sql_window_questions() -> List[Dict[str, str]]:
    return list(QUESTIONS)
