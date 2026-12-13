"""
Tests for preventing cross-user access to analysis records by changing record IDs (Issue #1583).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.analysis_ownership_guard import fetch_owned_analysis


def test_cross_user_access_blocked_without_leaking_existence():
    store = {
        "ana_100": {"id": "ana_100", "student_id": "alice", "ats_score": 91},
        "ana_200": {"id": "ana_200", "student_id": "bob", "ats_score": 78},
    }

    # Alice can access her own record
    ok = fetch_owned_analysis(store, "ana_100", "alice")
    assert ok["authorized"] is True
    assert ok["status_code"] == 200
    assert ok["record"]["ats_score"] == 91

    # Alice trying Bob's ID gets the exact same 404 response as a non-existent ID
    idor = fetch_owned_analysis(store, "ana_200", "alice")
    missing = fetch_owned_analysis(store, "ana_999", "alice")
    assert idor["authorized"] is False
    assert idor["status_code"] == 404
    assert idor["error"] == missing["error"]


def test_unauthenticated_access_returns_401():
    res = fetch_owned_analysis({}, "ana_100", None)
    assert res["authorized"] is False
    assert res["status_code"] == 401
