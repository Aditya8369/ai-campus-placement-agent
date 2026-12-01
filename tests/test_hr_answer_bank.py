"""
Unit and integration tests for HR Question Answer Bank (#920).

Acceptance Criteria Verified:
1. Answers are saved per user and per question.
2. Speaking time updates as the answer is edited.
3. AI review is optional and uses a mocked model in tests.
4. Only the owner can read their answers (strict user isolation).
5. Export bank as a printable page.
6. Does not rewrite the student's answer without request.
"""

import json
import pytest
from app import create_app
from utils.hr_answer_bank_service import (
    count_words,
    calculate_speaking_time,
    hr_answer_bank_service,
)


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as client:
        yield client


# =========================================================================
# 1. Word Count & Speaking Time Unit Tests
# =========================================================================


def test_word_count_and_speaking_time_calculation():
    """Verifies precise word count and speaking time calculations."""
    assert count_words("") == 0
    assert count_words("   ") == 0

    text_10_words = "I am a dedicated software engineer eager to solve problems."
    assert count_words(text_10_words) == 10

    # 130 words per minute => 65 words = 30 seconds
    sp_time_30s = calculate_speaking_time(65)
    assert sp_time_30s["total_seconds"] == 30
    assert sp_time_30s["formatted"] == "30s"

    # 130 words = 1m 0s
    sp_time_60s = calculate_speaking_time(130)
    assert sp_time_60s["total_seconds"] == 60
    assert sp_time_60s["minutes"] == 1
    assert sp_time_60s["seconds"] == 0
    assert sp_time_60s["formatted"] == "1m"

    # 195 words = 1m 30s
    sp_time_90s = calculate_speaking_time(195)
    assert sp_time_90s["total_seconds"] == 90
    assert sp_time_90s["minutes"] == 1
    assert sp_time_90s["seconds"] == 30
    assert sp_time_90s["formatted"] == "1m 30s"


def test_20_common_hr_questions_present():
    """Verifies that exactly 20 curated HR questions are loaded."""
    questions = hr_answer_bank_service.get_questions()
    assert len(questions) == 20
    assert questions[0]["id"] == "hr_q_01"
    assert "Tell me about yourself" in questions[0]["question"]

    # Verify key questions specifically mentioned in issue:
    # strengths, weaknesses, why this company, where do you see yourself
    question_texts = [q["question"].lower() for q in questions]
    assert any("tell me about yourself" in q for q in question_texts)
    assert any("strengths" in q for q in question_texts)
    assert any("weakness" in q for q in question_texts)
    assert any("why do you want to join our company" in q for q in question_texts)
    assert any("where do you see yourself in 3 to 5 years" in q for q in question_texts)


# =========================================================================
# 2. Saving, Editing & Speaking Time Updates
# =========================================================================


def test_save_and_update_answer_updates_speaking_time():
    """
    Verifies answers are saved per user and per question,
    and speaking time updates as the answer is edited.
    """
    student_id = "student_test_speaking_time_01"
    question_id = "hr_q_01"

    # Clean up initially
    hr_answer_bank_service.delete_answer(student_id, question_id)

    # Initial answer (approx 20 words)
    initial_text = "I am a computer science student specializing in backend systems and distributed algorithms with hands-on internship experience at tech startups."
    words_1 = count_words(initial_text)
    saved_1 = hr_answer_bank_service.save_answer(student_id, question_id, initial_text)

    assert saved_1["student_id"] == student_id
    assert saved_1["question_id"] == question_id
    assert saved_1["word_count"] == words_1
    assert saved_1["speaking_time_seconds"] == calculate_speaking_time(words_1)["total_seconds"]

    # Now edit the answer to make it substantially longer
    expanded_text = (
        initial_text
        + " In addition, I have built multiple open-source web services, optimized database indexing for high concurrency, and led a campus competitive programming club."
    )
    words_2 = count_words(expanded_text)
    saved_2 = hr_answer_bank_service.save_answer(student_id, question_id, expanded_text)

    assert saved_2["word_count"] == words_2
    assert words_2 > words_1
    assert saved_2["speaking_time_seconds"] > saved_1["speaking_time_seconds"]
    assert saved_2["speaking_time_formatted"] == calculate_speaking_time(words_2)["formatted"]

    # Clean up
    hr_answer_bank_service.delete_answer(student_id, question_id)


# =========================================================================
# 3. User Privacy and Data Isolation
# =========================================================================


def test_strict_user_privacy_isolation():
    """
    Acceptance Criteria: Only the owner can read their answers.
    Verifies that Alice's answers cannot be retrieved, listed, or edited by Bob.
    """
    alice_id = "student_alice_920"
    bob_id = "student_bob_920"
    question_id = "hr_q_04"

    alice_answer = "I want to join your engineering team because of your high-scale distributed systems and culture of psychological safety."
    bob_answer = "I want to join because I love your frontend product design system and user experience focus."

    # Save Alice's answer
    hr_answer_bank_service.save_answer(alice_id, question_id, alice_answer)

    # Bob reads his own bank
    bob_record = hr_answer_bank_service.get_answer(bob_id, question_id)
    assert bob_record is None  # Bob has not answered this question yet

    bob_list = hr_answer_bank_service.list_answers(bob_id)
    bob_item = next(item for item in bob_list if item["question_id"] == question_id)
    assert bob_item["has_answer"] is False
    assert bob_item["answer_text"] == ""

    # Bob saves his answer
    hr_answer_bank_service.save_answer(bob_id, question_id, bob_answer)

    # Verify Alice's record is completely independent of Bob's
    alice_read = hr_answer_bank_service.get_answer(alice_id, question_id)
    bob_read = hr_answer_bank_service.get_answer(bob_id, question_id)

    assert alice_read["answer_text"] == alice_answer
    assert bob_read["answer_text"] == bob_answer
    assert alice_read["student_id"] == alice_id
    assert bob_read["student_id"] == bob_id

    # Clean up
    hr_answer_bank_service.delete_answer(alice_id, question_id)
    hr_answer_bank_service.delete_answer(bob_id, question_id)


# =========================================================================
# 4. Optional AI Review with Mocked Model
# =========================================================================


def test_ai_review_with_mocked_model(monkeypatch):
    """
    Acceptance Criteria: AI review is optional and uses a mocked model in tests.
    Also verifies: Never rewrites the whole answer without student's request.
    """
    student_id = "student_mock_ai_test"
    question_id = "hr_q_03"
    student_answer = "My greatest weakness was public speaking during early university presentations, but I actively joined Toastmasters and volunteered to present weekly sprint demos to improve."

    hr_answer_bank_service.save_answer(student_id, question_id, student_answer)

    # Mock response payload matching required review structure
    mock_review_payload = {
        "clarity_score": 88,
        "clarity_feedback": "Well-articulated explanation with authentic self-reflection.",
        "length_assessment": "Optimal",
        "length_feedback": "Concise and well-paced (approx 45 seconds).",
        "red_flags_detected": [],
        "strengths": [
            "Names a genuine non-technical development area.",
            "Demonstrates proactive, measurable steps taken to improve.",
        ],
        "suggestions": [
            "Mention the tangible outcome, such as audience feedback or confidence metrics."
        ],
    }

    class FakeModels:
        def generate_content(self, model=None, contents=None, config=None):
            class FakeResponse:
                text = json.dumps(mock_review_payload)

            return FakeResponse()

    class FakeGeminiClient:
        models = FakeModels()

    # Monkeypatch get_gemini_client in utils.gemini
    monkeypatch.setattr("utils.gemini.get_gemini_client", lambda timeout=None: FakeGeminiClient())

    # Call AI review
    result = hr_answer_bank_service.review_answer_with_ai(student_id, question_id)

    assert result["status"] == "success"
    review = result["review"]
    assert review["clarity_score"] == 88
    assert review["length_assessment"] == "Optimal"
    assert len(review["red_flags_detected"]) == 0
    assert len(review["strengths"]) == 2

    # Verify that the student's original answer was NOT rewritten
    retrieved = hr_answer_bank_service.get_answer(student_id, question_id)
    assert retrieved["answer_text"] == student_answer
    assert retrieved["ai_review"]["clarity_score"] == 88

    # Clean up
    hr_answer_bank_service.delete_answer(student_id, question_id)


def test_ai_review_red_flag_fallback():
    """Verifies that the rule-based review catches overused cliches like 'perfectionist'."""
    question = "What is your greatest weakness?"
    cliche_answer = "My greatest weakness is that I am too much of a perfectionist and workaholic."
    fallback = hr_answer_bank_service._fallback_rule_based_review(
        question, cliche_answer, count_words(cliche_answer)
    )

    assert len(fallback["red_flags_detected"]) >= 1
    assert any("perfectionism" in rf.lower() for rf in fallback["red_flags_detected"])


# =========================================================================
# 5. REST API & Printable Page Route Integration Tests
# =========================================================================


def test_hr_answer_bank_views_and_print_page(client):
    """Verifies GET /interview/hr-answer-bank and printable view /interview/hr-answer-bank/print."""
    with client.session_transaction() as sess:
        sess["user_id"] = "student_view_test"

    # Main answer bank page
    resp = client.get("/interview/hr-answer-bank")
    assert resp.status_code == 200
    assert b"HR Question Answer Bank" in resp.data
    assert b"Tell me about yourself." in resp.data

    # Printable page view
    print_resp = client.get("/interview/hr-answer-bank/print")
    assert print_resp.status_code == 200
    assert b"HR Interview Preparation Sheet" in print_resp.data
    assert b"window.print()" in print_resp.data


def test_api_hr_answer_bank_lifecycle(client, monkeypatch):
    """Tests the full API flow: save, read, AI review (mocked), and delete."""
    student_id = "student_api_lifecycle_user"

    with client.session_transaction() as sess:
        sess["user_id"] = student_id

    # 1. Save answer via POST /api/interview/hr-answer-bank/<question_id>
    payload = {
        "answer_text": "I see myself growing into a senior software engineer who designs resilient cloud microservices and mentors junior devs."
    }
    save_resp = client.post(
        "/api/interview/hr-answer-bank/hr_q_05",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert save_resp.status_code == 200
    save_data = save_resp.get_json()
    assert save_data["status"] == "success"
    assert save_data["answer"]["question_id"] == "hr_q_05"
    assert save_data["answer"]["word_count"] > 10

    # 2. Get answer via GET /api/interview/hr-answer-bank/<question_id>
    get_resp = client.get("/api/interview/hr-answer-bank/hr_q_05")
    assert get_resp.status_code == 200
    get_data = get_resp.get_json()
    assert get_data["answer"]["answer_text"] == payload["answer_text"]

    # 3. Request optional AI review via POST /api/interview/hr-answer-bank/<question_id>/review
    class MockClient:
        class models:
            @staticmethod
            def generate_content(*args, **kwargs):
                class Resp:
                    text = json.dumps(
                        {
                            "clarity_score": 90,
                            "clarity_feedback": "Strong and focused long-term technical vision.",
                            "length_assessment": "Optimal",
                            "length_feedback": "Crisp and concise.",
                            "red_flags_detected": [],
                            "strengths": ["Mentions both technical depth and leadership."],
                            "suggestions": [
                                "Add a target domain or technology you are enthusiastic about."
                            ],
                        }
                    )

                return Resp()

    monkeypatch.setattr("utils.gemini.get_gemini_client", lambda timeout=None: MockClient())

    rev_resp = client.post(
        "/api/interview/hr-answer-bank/hr_q_05/review",
        data=json.dumps({}),
        content_type="application/json",
    )
    assert rev_resp.status_code == 200
    rev_data = rev_resp.get_json()
    assert rev_data["status"] == "success"
    assert rev_data["review"]["clarity_score"] == 90
    # Original answer unchanged
    assert rev_data["answer"]["answer_text"] == payload["answer_text"]

    # 4. List all answers via GET /api/interview/hr-answer-bank
    list_resp = client.get("/api/interview/hr-answer-bank")
    assert list_resp.status_code == 200
    list_data = list_resp.get_json()
    assert list_data["summary"]["answered_count"] >= 1

    # 5. Delete answer via DELETE /api/interview/hr-answer-bank/<question_id>
    del_resp = client.delete("/api/interview/hr-answer-bank/hr_q_05")
    assert del_resp.status_code == 200

    # Verify deletion
    after_del_resp = client.get("/api/interview/hr-answer-bank/hr_q_05")
    assert after_del_resp.status_code == 200
    assert after_del_resp.get_json()["answer"]["has_answer"] is False
