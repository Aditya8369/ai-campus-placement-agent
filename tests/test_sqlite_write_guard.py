"""
Tests for preventing concurrent analysis writes from corrupting SQLite records (Issue #1590).
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.sqlite_write_guard import SafeSQLiteWriter


def test_concurrent_analysis_writes_succeed_without_corruption(tmp_path):
    db_file = str(tmp_path / "concurrent_analyses.db")
    writer = SafeSQLiteWriter(db_path=db_file)

    def worker(idx: int):
        return writer.upsert_analysis(
            analysis_id=f"ana_{idx}",
            student_id="stu_1590",
            ats_score=70 + (idx % 30),
            payload_json=f'{{"idx": {idx}}}',
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(worker, range(24)))

    assert len(results) == 24
    assert writer.count_records() == 24
