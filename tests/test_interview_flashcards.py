"""
Unit tests for Interview Flashcards Spaced Repetition System (#919).
Verifies:
1. Low-scored questions generate a card once, without duplicates.
2. Review ratings change the next due date as documented (SM-2 algorithm).
3. Suspended cards never appear as due.
4. Unit tests cover the scheduling algorithm.
5. Strict privacy isolation across students.
"""

import uuid
import datetime
import pytest
from app import create_app
from utils.interview_flashcard_service import (
    InterviewFlashcardService,
    calculate_sm2,
    normalize_rating,
    hash_question,
    MIN_EASE_FACTOR,
)


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as client:
        yield client


# =========================================================================
# 1. SM-2 Algorithm Unit Tests
# =========================================================================

def test_sm2_initial_pass_stages():
    """Verifies standard SM-2 intervals progression: 1d -> 6d -> (interval * EF)."""
    # Repetition 0 (first successful review with quality 4)
    rep1, int1, ef1 = calculate_sm2(quality=4, repetition=0, interval=1, ease_factor=2.5)
    assert rep1 == 1
    assert int1 == 1
    assert ef1 == 2.5  # q=4 leaves EF unchanged: EF + (0.1 - (1) * (0.08 + 0.02)) = EF + 0

    # Repetition 1 (second successful review with quality 4)
    rep2, int2, ef2 = calculate_sm2(quality=4, repetition=rep1, interval=int1, ease_factor=ef1)
    assert rep2 == 2
    assert int2 == 6
    assert ef2 == 2.5

    # Repetition 2 (third successful review with quality 4)
    rep3, int3, ef3 = calculate_sm2(quality=4, repetition=rep2, interval=int2, ease_factor=ef2)
    assert rep3 == 3
    assert int3 == round(6 * 2.5)  # 15 days
    assert ef3 == 2.5


def test_sm2_failure_resets_repetition_and_interval():
    """Verifies that quality < 3 resets interval to 1 day and repetition to 0."""
    # Start at high repetition and interval
    rep, interval, ef = calculate_sm2(quality=1, repetition=4, interval=30, ease_factor=2.5)
    assert rep == 0
    assert interval == 1
    assert ef < 2.5  # EF decreases on failure


def test_sm2_ease_factor_bounds():
    """Verifies EF floors at 1.3 and never drops below minimum even with repeated failures."""
    ef = 1.4
    for _ in range(10):
        _, _, ef = calculate_sm2(quality=0, repetition=0, interval=1, ease_factor=ef)
    assert ef == MIN_EASE_FACTOR

    # Perfect recall (q=5) increases EF
    _, _, higher_ef = calculate_sm2(quality=5, repetition=0, interval=1, ease_factor=2.5)
    assert higher_ef > 2.5


def test_normalize_rating():
    """Verifies string ratings map cleanly to 0..5 scale."""
    assert normalize_rating("again") == 1
    assert normalize_rating("forgot") == 1
    assert normalize_rating("hard") == 3
    assert normalize_rating("good") == 4
    assert normalize_rating("easy") == 5
    assert normalize_rating(5) == 5
    assert normalize_rating(0) == 0


# =========================================================================
# 2. Deduplication & Low-Score Trigger Tests
# =========================================================================

def test_low_score_creates_card_once_without_duplicates():
    """
    Acceptance Criteria 1:
    Low-scored questions generate a card once, without duplicates.
    """
    student_id = f"test_student_dedup_{uuid.uuid4().hex[:8]}"
    question = "Can you describe a challenging bug you debugged in production?"

    # 1. High score (e.g. 85%) does not create a card
    high_score_res = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=question,
        score=85.0,
        threshold=70.0
    )
    assert high_score_res["created"] is False
    assert "above_threshold" in high_score_res["reason"]

    # 2. Low score (e.g. 45%) creates the card
    first_res = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=question,
        score=45.0,
        category="Technical",
        topic="Debugging",
        model_answer="Outline reproduction steps, root cause analysis, telemetry, and fix.",
        key_points=["Isolate failure", "Check distributed logs", "Add regression test"],
        threshold=70.0
    )
    assert first_res["created"] is True
    assert first_res["card"] is not None
    card_id = first_res["card"]["id"]
    assert first_res["card"]["status"] == "active"
    assert first_res["card"]["repetition_number"] == 0

    # 3. Second low score on the SAME question
    # (with whitespace/casing variation) must NOT create duplicate
    duplicate_q = "  can you describe a challenging BUG you debugged in production?  "
    second_res = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=duplicate_q,
        score=40.0,
        threshold=70.0
    )
    assert second_res["created"] is False
    assert second_res["reason"] == "already_exists"
    assert second_res["card"]["id"] == card_id

    # Check total cards enrolled for student is strictly 1
    cards = InterviewFlashcardService.list_student_cards(student_id)
    matching_cards = [c for c in cards if c["question_hash"] == hash_question(question)]
    assert len(matching_cards) == 1


# =========================================================================
# 3. Review Ratings Change Next Due Date Tests
# =========================================================================

def test_review_ratings_change_next_due_date():
    """
    Acceptance Criteria 2:
    Review ratings change the next due date as documented (SM-2 algorithm).
    """
    student_id = f"test_student_review_{uuid.uuid4().hex[:8]}"
    question = "What are the core differences between TCP and UDP?"

    res = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=question,
        score=50.0,
        category="Technical"
    )
    card_id = res["card"]["id"]

    # Fixed base review timestamp
    base_time = datetime.datetime(2026, 5, 1, 10, 0, 0, tzinfo=datetime.timezone.utc)

    # First review: Good (rating=4) -> interval = 1 day, next due = base_time + 1 day
    rev1 = InterviewFlashcardService.process_review(
        student_id=student_id,
        card_id=card_id,
        rating="good",
        reviewed_at=base_time
    )
    assert rev1["interval_days"] == 1
    assert rev1["card"]["repetition_number"] == 1
    expected_due_1 = base_time + datetime.timedelta(days=1)
    assert rev1["card"]["next_review_at"] == expected_due_1.isoformat()

    # Second review: Good (rating=4) -> interval = 6 days, next due = time2 + 6 days
    time_2 = expected_due_1
    rev2 = InterviewFlashcardService.process_review(
        student_id=student_id,
        card_id=card_id,
        rating=4,
        reviewed_at=time_2
    )
    assert rev2["interval_days"] == 6
    assert rev2["card"]["repetition_number"] == 2
    expected_due_2 = time_2 + datetime.timedelta(days=6)
    assert rev2["card"]["next_review_at"] == expected_due_2.isoformat()

    # Third review: Failed recall (rating='again' / 1) -> interval resets to 1 day, rep resets to 0
    time_3 = expected_due_2
    rev3 = InterviewFlashcardService.process_review(
        student_id=student_id,
        card_id=card_id,
        rating="again",
        reviewed_at=time_3
    )
    assert rev3["interval_days"] == 1
    assert rev3["card"]["repetition_number"] == 0
    expected_due_3 = time_3 + datetime.timedelta(days=1)
    assert rev3["card"]["next_review_at"] == expected_due_3.isoformat()


# =========================================================================
# 4. Suspended Cards Never Appear As Due Tests
# =========================================================================

def test_suspended_cards_never_appear_as_due():
    """
    Acceptance Criteria 3:
    Suspended cards never appear as due.
    """
    student_id = f"test_student_suspend_{uuid.uuid4().hex[:8]}"
    question = "How do you handle conflict with a senior engineer?"

    res = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_id,
        question=question,
        score=55.0,
        due_immediately=True
    )
    card_id = res["card"]["id"]

    # When active and due_immediately=True, card should be due now
    due_cards_initial = InterviewFlashcardService.get_due_cards(student_id)
    due_ids = [c["id"] for c in due_cards_initial]
    assert card_id in due_ids
    assert InterviewFlashcardService.get_due_count(student_id) >= 1

    # Suspend the card
    suspend_res = InterviewFlashcardService.suspend_card(student_id, card_id)
    assert suspend_res["status"] == "suspended"

    # Suspended card MUST NEVER appear in due cards or due count
    due_cards_after_suspend = InterviewFlashcardService.get_due_cards(student_id)
    assert card_id not in [c["id"] for c in due_cards_after_suspend]

    # Even with check_time in the distant future, suspended card is NEVER due
    future_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365)
    future_due = InterviewFlashcardService.get_due_cards(student_id, as_of_date=future_time)
    assert card_id not in [c["id"] for c in future_due]

    # Reactivate / Unsuspend card
    InterviewFlashcardService.unsuspend_card(student_id, card_id)
    due_cards_after_unsuspend = InterviewFlashcardService.get_due_cards(student_id)
    assert card_id in [c["id"] for c in due_cards_after_unsuspend]


# =========================================================================
# 5. Privacy & User Isolation Tests
# =========================================================================

def test_card_privacy_and_isolation():
    """Verifies that all flashcard operations strictly isolate student data."""
    student_a = f"student_a_{uuid.uuid4().hex[:8]}"
    student_b = f"student_b_{uuid.uuid4().hex[:8]}"

    res_a = InterviewFlashcardService.create_flashcard_from_low_score(
        student_id=student_a,
        question="What is dependency injection?",
        score=40.0
    )
    card_a_id = res_a["card"]["id"]

    # Student B cannot see card A in their deck or due queue
    b_cards = InterviewFlashcardService.list_student_cards(student_b)
    assert card_a_id not in [c["id"] for c in b_cards]

    b_due = InterviewFlashcardService.get_due_cards(student_b)
    assert card_a_id not in [c["id"] for c in b_due]

    # Student B cannot retrieve Card A
    assert InterviewFlashcardService.get_card_by_id(student_b, card_a_id) is None

    # Student B cannot review or suspend Card A
    with pytest.raises(ValueError):
        InterviewFlashcardService.process_review(student_b, card_a_id, rating="good")

    with pytest.raises(ValueError):
        InterviewFlashcardService.suspend_card(student_b, card_a_id)

    # Student B cannot delete Card A
    assert InterviewFlashcardService.delete_card(student_b, card_a_id) is False
    assert InterviewFlashcardService.get_card_by_id(student_a, card_a_id) is not None

    # Student A can delete their own card
    assert InterviewFlashcardService.delete_card(student_a, card_a_id) is True
    assert InterviewFlashcardService.get_card_by_id(student_a, card_a_id) is None


# =========================================================================
# 6. REST API Endpoints Integration Tests
# =========================================================================

def test_flashcard_api_endpoints(client):
    """Verifies the REST API routes for flashcard listing, review, suspension, and deletion."""
    test_user = f"api_student_{uuid.uuid4().hex[:8]}"
    with client.session_transaction() as sess:
        sess["user_id"] = test_user

    # 1. Create a flashcard via API
    create_resp = client.post("/api/interview/flashcards/create", json={
        "question": f"What is synchronous vs asynchronous code? {uuid.uuid4().hex[:6]}",
        "score": 50,
        "category": "Technical",
        "topic": "Concurrency",
        "key_points": ["Non-blocking I/O", "Event loop", "Promises and callbacks"],
        "model_answer": (
            "Synchronous operations block execution while async allows concurrent handling."
        )
    })
    assert create_resp.status_code in [200, 201]
    res_json = create_resp.get_json()
    assert res_json["status"] in ["success", "noop"]
    card_id = res_json["result"]["card"]["id"]

    # 2. View flashcards page (GET /interview/flashcards)
    page_resp = client.get("/interview/flashcards")
    assert page_resp.status_code == 200
    assert b"Interview Spaced Repetition Flashcards" in page_resp.data

    # 3. Check due cards endpoint (GET /api/interview/flashcards/due)
    due_resp = client.get("/api/interview/flashcards/due")
    assert due_resp.status_code == 200
    due_data = due_resp.get_json()
    assert due_data["status"] == "success"
    assert due_data["due_count"] >= 1

    # 4. Check due count endpoint (GET /api/interview/flashcards/due-count)
    count_resp = client.get("/api/interview/flashcards/due-count")
    assert count_resp.status_code == 200
    assert count_resp.get_json()["due_count"] >= 1

    # 5. Review card endpoint (POST /api/interview/flashcards/<card_id>/review)
    rev_resp = client.post(f"/api/interview/flashcards/{card_id}/review", json={
        "rating": "good"
    })
    assert rev_resp.status_code == 200
    rev_json = rev_resp.get_json()
    assert rev_json["status"] == "success"
    assert rev_json["review"]["interval_days"] == 1

    # 6. Suspend card endpoint (POST /api/interview/flashcards/<card_id>/suspend)
    susp_resp = client.post(f"/api/interview/flashcards/{card_id}/suspend")
    assert susp_resp.status_code == 200
    assert susp_resp.get_json()["result"]["status"] == "suspended"

    # Verify due count is now 0 for this card
    due_after_susp = client.get("/api/interview/flashcards/due")
    assert card_id not in [c["id"] for c in due_after_susp.get_json()["due_cards"]]

    # 7. Unsuspend card endpoint (POST /api/interview/flashcards/<card_id>/unsuspend)
    unsusp_resp = client.post(f"/api/interview/flashcards/{card_id}/unsuspend")
    assert unsusp_resp.status_code == 200
    assert unsusp_resp.get_json()["result"]["status"] == "active"

    # 8. Delete card endpoint (DELETE /api/interview/flashcards/<card_id>)
    del_resp = client.delete(f"/api/interview/flashcards/{card_id}")
    assert del_resp.status_code == 200
    assert del_resp.get_json()["status"] == "success"
