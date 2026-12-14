import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.cs_flashcards import cs_flashcards_bp
from config import Config
from utils.flashcard_engine import (
    FlashcardEngineError,
    get_flashcard_deck,
    record_flashcard_review,
    reset_flashcard_progress,
)


@pytest.fixture
def isolated_flashcard_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_cs_flashcards.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_flashcards_app(isolated_flashcard_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-flashcards-secret"
    test_app.register_blueprint(cs_flashcards_bp)
    return test_app


@pytest.mark.parametrize("subject", ["OS", "DBMS", "CN", "OOPS"])
def test_subject_filtering_returns_matching_core_cs_cards(isolated_flashcard_db, subject):
    deck = get_flashcard_deck(
        user_id="user-cs-1",
        subject_filter=subject,
        db_path=isolated_flashcard_db,
    )
    assert deck["subject_filter"] == subject
    assert len(deck["cards"]) >= 4
    assert all(card["subject"] == subject for card in deck["cards"])


def test_spaced_repetition_state_transitions_and_mastery_summary(isolated_flashcard_db):
    user_id = "user-sr-1"

    # Mark os-01 as needs_review -> streak=0, interval_days=0
    s1 = record_flashcard_review(
        user_id=user_id,
        card_id="os-01",
        rating="needs_review",
        db_path=isolated_flashcard_db,
    )
    assert s1["status"] == "needs_review"
    assert s1["streak"] == 0
    assert s1["interval_days"] == 0

    # Mark os-02 as mastered twice -> streak increments and interval expands (1d -> 3d)
    m1 = record_flashcard_review(
        user_id=user_id,
        card_id="os-02",
        rating="mastered",
        db_path=isolated_flashcard_db,
    )
    assert m1["status"] == "mastered"
    assert m1["streak"] == 1
    assert m1["interval_days"] == 1

    m2 = record_flashcard_review(
        user_id=user_id,
        card_id="os-02",
        rating="mastered",
        db_path=isolated_flashcard_db,
    )
    assert m2["streak"] == 2
    assert m2["interval_days"] == 3

    os_deck = get_flashcard_deck(
        user_id=user_id,
        subject_filter="OS",
        db_path=isolated_flashcard_db,
    )
    assert os_deck["summary"]["mastered"] == 1
    assert os_deck["summary"]["needs_review"] == 1
    assert os_deck["summary"]["mastery_pct"] == 25.0

    # Needs-review filter returns only os-01
    review_only = get_flashcard_deck(
        user_id=user_id,
        subject_filter="OS",
        only_needs_review=True,
        db_path=isolated_flashcard_db,
    )
    assert [c["id"] for c in review_only["cards"]] == ["os-01"]

    # Reset progress clears user state cleanly
    cleared = reset_flashcard_progress(
        user_id=user_id,
        subject_filter="OS",
        db_path=isolated_flashcard_db,
    )
    assert cleared == 2


def test_invalid_subject_or_card_id_rejected(isolated_flashcard_db):
    with pytest.raises(FlashcardEngineError, match="Unsupported subject"):
        get_flashcard_deck(
            user_id="user-val",
            subject_filter="QUANTUM_PHYSICS",
            db_path=isolated_flashcard_db,
        )

    with pytest.raises(FlashcardEngineError, match="Unknown flashcard ID"):
        record_flashcard_review(
            user_id="user-val",
            card_id="non-existent-999",
            rating="mastered",
            db_path=isolated_flashcard_db,
        )


def test_cs_flashcards_blueprint_routes(standalone_flashcards_app):
    client = standalone_flashcards_app.test_client()

    page = client.get("/cs-flashcards")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Technical Core CS Rapid-Fire Flashcards" in html
    assert 'role="button"' in html

    review_resp = client.post(
        "/api/flashcards/review",
        json={
            "card_id": "dbms-01",
            "rating": "mastered",
            "subject_filter": "DBMS",
        },
    )
    assert review_resp.status_code == 200
    body = review_resp.get_json()
    assert body["success"] is True
    assert body["card_state"]["status"] == "mastered"
    assert body["summary"]["mastered"] == 1
