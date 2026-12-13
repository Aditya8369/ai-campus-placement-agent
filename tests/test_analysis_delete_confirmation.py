"""
Tests for confirming the selected analysis before deleting a history record (Issue #1592).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.analysis_delete_confirmation import AnalysisDeleteConfirmationService


def test_confirmation_token_bound_to_selected_record_and_single_use():
    svc = AnalysisDeleteConfirmationService(ttl_seconds=300)
    req = svc.request_delete_confirmation(
        student_id="stu_1592",
        analysis_record={
            "id": "ana_42",
            "target_role": "Backend Engineer",
            "company": "Stripe",
            "ats_score": 89,
            "created_at": "2026-12-01",
        },
    )
    assert req["success"] is True
    assert req["confirmation_required"] is True
    assert "Backend Engineer" in req["prompt_message"]
    assert "Stripe" in req["prompt_message"]
    token = req["confirmation_token"]

    # Attempting to delete a different analysis ID with this token must fail
    mismatch = svc.verify_and_consume_confirmation("stu_1592", "ana_99", token)
    assert mismatch["confirmed"] is False
    assert "mismatch" in mismatch["error"].lower()

    # Deleting the matching analysis ID succeeds once
    ok = svc.verify_and_consume_confirmation("stu_1592", "ana_42", token)
    assert ok["confirmed"] is True

    # Reusing the same token must fail
    replay = svc.verify_and_consume_confirmation("stu_1592", "ana_42", token)
    assert replay["confirmed"] is False


def test_expired_confirmation_token_rejected():
    svc = AnalysisDeleteConfirmationService(ttl_seconds=-1)
    req = svc.request_delete_confirmation("stu_1592", {"id": "ana_1"})
    res = svc.verify_and_consume_confirmation("stu_1592", "ana_1", req["confirmation_token"])
    assert res["confirmed"] is False
    assert "expired" in res["error"].lower()
