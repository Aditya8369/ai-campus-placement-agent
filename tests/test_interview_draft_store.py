"""
Tests for keeping interview answer drafts after accidental page refresh (Issue #1605).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.interview_draft_store import InterviewDraftStore


def test_save_restore_and_clear_interview_draft():
    store = InterviewDraftStore(ttl_seconds=3600)

    save_res = store.save_draft(
        student_id="stu_1605",
        session_id="sess_99",
        question_id="q_1",
        answer_text="In my internship, I optimized SQL queries by adding composite indexes...",
    )
    assert save_res["success"] is True
    assert save_res["character_count"] > 20

    loaded = store.load_draft("stu_1605", "sess_99", "q_1")
    assert loaded["has_draft"] is True
    assert "composite indexes" in loaded["answer_text"]

    cleared = store.clear_draft("stu_1605", "sess_99", "q_1")
    assert cleared["removed"] is True

    after = store.load_draft("stu_1605", "sess_99", "q_1")
    assert after["has_draft"] is False


def test_expired_draft_is_not_restored():
    store = InterviewDraftStore(ttl_seconds=-1)
    store.save_draft("stu_1605", "sess_100", "q_2", "Stale draft")
    loaded = store.load_draft("stu_1605", "sess_100", "q_2")
    assert loaded["has_draft"] is False
    assert loaded["expired"] is True
