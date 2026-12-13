"""
Tests for database connection leak detection (Issue #1270).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.db_connection_leak_detector import ConnectionLeakTracker


def test_detects_unreleased_connection_without_exposing_data():
    tracker = ConnectionLeakTracker()
    fake_conn_1 = object()
    fake_conn_2 = object()

    tracker.register_acquire(fake_conn_1, source="routes/jobs.py:42")
    tracker.register_acquire(fake_conn_2, source="routes/analysis.py:88")
    tracker.register_release(fake_conn_1)

    leaks = tracker.detect_leaks()
    assert len(leaks) == 1
    assert leaks[0]["caller"] == "routes/analysis.py:88"
    assert "not released" in leaks[0]["warning"].lower()
