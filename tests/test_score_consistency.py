"""
Tests for ensuring report exports use the same score values as the dashboard (Issue #1594).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.score_consistency import (
    extract_canonical_scores,
    verify_export_matches_dashboard,
)


def test_canonical_scores_match_across_dashboard_and_exports():
    raw_analysis = {
        "ats_score": 84.6,
        "skill_match_score": 79.5,
        "experience_score": 88.2,
    }
    dashboard_scores = extract_canonical_scores(raw_analysis)
    export_scores = extract_canonical_scores(raw_analysis)

    assert dashboard_scores["ats_score"] == 85
    assert dashboard_scores["skill_match_score"] == 80
    assert dashboard_scores["experience_score"] == 88
    assert verify_export_matches_dashboard(dashboard_scores, export_scores)["consistent"] is True


def test_clamps_out_of_range_and_handles_legacy_score_key():
    legacy = {"score": 105, "skill_match_score": -10, "experience_score": "invalid"}
    scores = extract_canonical_scores(legacy)
    assert scores["ats_score"] == 100
    assert scores["skill_match_score"] == 0
    assert scores["experience_score"] == 100


def test_verify_export_detects_mismatch():
    res = verify_export_matches_dashboard(
        {"ats_score": 85, "skill_match_score": 80, "experience_score": 88, "overall_readiness_score": 84},
        {"ats_score": 84, "skill_match_score": 80, "experience_score": 88, "overall_readiness_score": 84},
    )
    assert res["consistent"] is False
    assert "ats_score" in res["mismatches"]
