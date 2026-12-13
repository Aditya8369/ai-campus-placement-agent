"""
Tests for preventing duplicate application records after repeated form submission (Issue #1607).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.application_dedup_guard import DuplicateApplicationGuard


def test_repeated_submission_with_same_idempotency_key_returns_existing():
    guard = DuplicateApplicationGuard(dedup_window_seconds=300)

    first = guard.submit_application(
        student_id="stu_1",
        company="Google",
        role="Software Engineer",
        idempotency_key="req-001",
    )
    assert first["success"] is True
    assert first["created"] is True
    assert first["deduplicated"] is False

    second = guard.submit_application(
        student_id="stu_1",
        company="Google",
        role="Software Engineer",
        idempotency_key="req-001",
    )
    assert second["success"] is True
    assert second["created"] is False
    assert second["deduplicated"] is True
    assert second["reason"] == "idempotency_key"
    assert second["application"]["id"] == first["application"]["id"]
    assert len(guard.list_applications("stu_1")) == 1


def test_repeated_submission_without_key_deduplicated_by_company_and_role():
    guard = DuplicateApplicationGuard(dedup_window_seconds=300)

    first = guard.submit_application("stu_2", "Amazon", "SDE Intern")
    second = guard.submit_application("stu_2", "  amazon ", "sde intern ")

    assert first["created"] is True
    assert second["created"] is False
    assert second["deduplicated"] is True
    assert second["reason"] == "matching_company_and_role"
    assert len(guard.list_applications("stu_2")) == 1


def test_different_students_or_roles_are_not_blocked():
    guard = DuplicateApplicationGuard(dedup_window_seconds=300)
    r1 = guard.submit_application("stu_1", "Microsoft", "SWE")
    r2 = guard.submit_application("stu_2", "Microsoft", "SWE")
    r3 = guard.submit_application("stu_1", "Microsoft", "PM")

    assert r1["created"] is True
    assert r2["created"] is True
    assert r3["created"] is True


def test_missing_required_fields_returns_error():
    guard = DuplicateApplicationGuard()
    res = guard.submit_application("", "Google", "")
    assert res["success"] is False
    assert res["created"] is False
