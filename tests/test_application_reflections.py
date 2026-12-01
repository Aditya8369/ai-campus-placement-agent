"""
Tests for Application Round Reflections Journal (#986).

Covers:
1. Adding reflections per completed round and editing them later (round-completion gate + upsert/PUT).
2. Case-insensitive recurring topic aggregation and practice area linking.
3. Strict owner-only permissions across API and HTML endpoints (read/edit/delete isolation).
4. HTML escaping of reflection content and topics on `/reflections`.
"""

import uuid

import pytest

import config
from utils.application_reflections_service import (
    ApplicationReflectionsService,
    ensure_reflections_tables,
    map_topic_to_practice_links,
)
from utils.database import init_db, save_job_application


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "reflections_test.db"
    monkeypatch.setattr(config, "DATABASE_PATH", str(db_path))
    init_db()
    ensure_reflections_tables()
    return db_path


def _seed_app(student_id: str, company: str, role: str = "Software Engineer") -> str:
    app_id = f"app-{uuid.uuid4().hex[:10]}"
    save_job_application(
        app_id=app_id,
        student_id=student_id,
        company_name=company,
        role_title=role,
        status="Interview",
    )
    return app_id


def test_reflection_requires_completed_round_and_can_be_added_and_edited(isolated_db):
    """A reflection cannot be saved until the round is complete, then can be added per round and edited."""
    app_id = _seed_app("alice", "Acme Corp")

    r1 = ApplicationReflectionsService.create_round("alice", app_id, "Technical Round 1", completed=False)
    assert r1["is_completed"] is False

    # Incomplete round rejects reflection creation
    with pytest.raises(ValueError) as exc:
        ApplicationReflectionsService.save_reflection(
            student_id="alice",
            application_id=app_id,
            round_id=r1["id"],
            went_well="Clear walkthrough",
            what_was_hard="DP state transition",
            topics_to_revise=["Dynamic Programming"],
            confidence_rating=3,
        )
    assert "complete" in str(exc.value).lower()

    # Mark round complete, then add reflection
    completed_r1 = ApplicationReflectionsService.mark_round_complete("alice", app_id, r1["id"])
    assert completed_r1["is_completed"] is True

    ref1 = ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=app_id,
        round_id=r1["id"],
        went_well="Explained API caching well",
        what_was_hard="Recursive DP optimization",
        topics_to_revise=["Dynamic Programming", "SQL Indexing"],
        confidence_rating=3,
    )
    assert ref1["round_id"] == r1["id"]
    assert ref1["confidence_rating"] == 3

    # Second round on the same application gets its own independent reflection
    r2 = ApplicationReflectionsService.create_round("alice", app_id, "System Design Round", completed=True)
    ref2 = ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=app_id,
        round_id=r2["id"],
        went_well="Good schema trade-offs",
        what_was_hard="Sharding calculations",
        topics_to_revise="System Design, dynamic programming",
        confidence_rating=4,
    )
    assert ref2["id"] != ref1["id"]

    # Edit ref1 later and verify update persists cleanly
    edited = ApplicationReflectionsService.save_reflection(
        student_id="alice",
        reflection_id=ref1["id"],
        went_well="Explained Redis cache invalidation clearly",
        what_was_hard="DP memoization edge case",
        topics_to_revise=["Dynamic Programming", "SQL Indexing", "Caching"],
        confidence_rating=5,
    )
    assert edited["id"] == ref1["id"]
    assert edited["confidence_rating"] == 5
    assert "Redis cache invalidation" in edited["went_well"]

    rounds = ApplicationReflectionsService.list_rounds_with_reflections("alice", app_id)
    assert len(rounds) == 2
    assert rounds[0]["reflection"]["confidence_rating"] == 5
    assert rounds[1]["reflection"]["round_name"] == "System Design Round"


def test_case_insensitive_recurring_topic_aggregation_and_practice_links(isolated_db):
    """Recurring topics aggregate case-insensitively across rounds and map to practice links."""
    app1 = _seed_app("alice", "Acme Corp")
    app2 = _seed_app("alice", "Globex")
    app3 = _seed_app("alice", "Initech")

    r1 = ApplicationReflectionsService.create_round("alice", app1, "OA", completed=True)
    r2 = ApplicationReflectionsService.create_round("alice", app2, "Tech 1", completed=True)
    r3 = ApplicationReflectionsService.create_round("alice", app3, "Tech 2", completed=True)

    ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=app1,
        round_id=r1["id"],
        went_well="Finished array problem quickly",
        what_was_hard="DP bottom-up transition",
        topics_to_revise=["Dynamic Programming", "SQL Joins", "sql joins"],
        confidence_rating=2,
    )
    ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=app2,
        round_id=r2["id"],
        went_well="Strong communication",
        what_was_hard="DP bitmask problem",
        topics_to_revise=["dynamic programming", "STAR Behavioral Stories"],
        confidence_rating=4,
    )
    ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=app3,
        round_id=r3["id"],
        went_well="Good complexity analysis",
        what_was_hard="DP state space reduction",
        topics_to_revise="  DYNAMIC   PROGRAMMING  ",
        confidence_rating=3,
    )

    dashboard = ApplicationReflectionsService.get_reflections_dashboard_data("alice")
    assert dashboard["summary"]["total_reflections"] == 3
    assert dashboard["summary"]["average_confidence"] == 3.0
    assert dashboard["summary"]["top_topic"].lower() == "dynamic programming"

    topics_by_norm = {t["normalized_topic"]: t for t in dashboard["topics"]}
    dp_item = topics_by_norm["dynamic programming"]
    assert dp_item["count"] == 3
    assert dp_item["is_recurring"] is True
    assert dp_item["average_confidence"] == 3.0
    assert dp_item["companies"] == ["Acme Corp", "Globex", "Initech"]
    assert any(lnk["url"].startswith("/coding-practice") for lnk in dp_item["practice_links"])

    # Same-round duplicate casing ("SQL Joins", "sql joins") counts once for that round
    assert topics_by_norm["sql joins"]["count"] == 1
    assert any(lnk["url"].startswith("/interview/question-bank") for lnk in topics_by_norm["sql joins"]["practice_links"])

    star_links = map_topic_to_practice_links("STAR Behavioral Stories")
    assert any(lnk["url"] == "/stories" for lnk in star_links)


def test_service_enforces_strict_owner_permissions(isolated_db):
    """Non-owners cannot read, edit, delete, or list another user's rounds or reflections."""
    alice_app = _seed_app("alice", "Acme Corp")
    alice_round = ApplicationReflectionsService.create_round("alice", alice_app, "Tech Round", completed=True)
    alice_ref = ApplicationReflectionsService.save_reflection(
        student_id="alice",
        application_id=alice_app,
        round_id=alice_round["id"],
        went_well="Private strength note",
        what_was_hard="Private struggle note",
        topics_to_revise=["Graphs"],
        confidence_rating=3,
    )

    with pytest.raises(PermissionError):
        ApplicationReflectionsService.get_reflection("bob", alice_ref["id"])

    with pytest.raises(PermissionError):
        ApplicationReflectionsService.save_reflection(
            student_id="bob",
            reflection_id=alice_ref["id"],
            went_well="Tampered",
            what_was_hard="Tampered",
            topics_to_revise=["Tampered"],
            confidence_rating=1,
        )

    with pytest.raises(PermissionError):
        ApplicationReflectionsService.delete_reflection("bob", alice_ref["id"])

    with pytest.raises(PermissionError):
        ApplicationReflectionsService.list_rounds_with_reflections("bob", alice_app)

    assert ApplicationReflectionsService.list_user_reflections("bob") == []


def test_http_routes_permissions_aggregation_and_html_escaping(isolated_db):
    """API/HTML routes enforce auth + ownership, aggregate topics, and escape unsafe HTML."""
    from app import app

    app.config["TESTING"] = True
    app.config["ENFORCE_LOGIN_IN_TESTS"] = True
    app.config["WTF_CSRF_ENABLED"] = False

    alice_app = _seed_app("user-alice", "Acme Corp", "Backend Engineer")

    # 1. Unauthenticated access rejected
    with app.test_client() as anon_client:
        unauth_api = anon_client.get("/api/reflections")
        assert unauth_api.status_code == 401
        unauth_page = anon_client.get("/reflections")
        assert unauth_page.status_code == 302

    # 2. Alice creates rounds, completes one, adds a reflection containing XSS payload, and edits it
    with app.test_client() as alice_client:
        with alice_client.session_transaction() as sess:
            sess["user_id"] = "user-alice"

        rnd_resp = alice_client.post(
            f"/api/applications/{alice_app}/rounds",
            json={"round_name": "Technical Round 1", "completed": False},
        )
        assert rnd_resp.status_code == 201
        round_id = rnd_resp.get_json()["round"]["id"]

        blocked_resp = alice_client.post(
            f"/api/applications/{alice_app}/rounds/{round_id}/reflection",
            json={"went_well": "Early attempt", "confidence_rating": 4},
        )
        assert blocked_resp.status_code == 400

        comp_resp = alice_client.post(f"/api/applications/{alice_app}/rounds/{round_id}/complete")
        assert comp_resp.status_code == 200
        assert comp_resp.get_json()["can_reflect"] is True

        create_resp = alice_client.post(
            f"/api/applications/{alice_app}/rounds/{round_id}/reflection",
            json={
                "went_well": "Explained indexing <script>alert(1)</script>",
                "what_was_hard": "Dynamic programming edge cases",
                "topics_to_revise": ["Dynamic Programming", "SQL Joins"],
                "confidence_rating": 4,
            },
        )
        assert create_resp.status_code == 201
        ref_id = create_resp.get_json()["reflection"]["id"]

        edit_resp = alice_client.put(
            f"/api/reflections/{ref_id}",
            json={
                "went_well": "Explained indexing <script>alert(1)</script> cleanly",
                "topics_to_revise": ["Dynamic Programming", "sql joins"],
                "confidence_rating": 5,
            },
        )
        assert edit_resp.status_code == 200
        assert edit_resp.get_json()["reflection"]["confidence_rating"] == 5

        page_resp = alice_client.get("/reflections")
        assert page_resp.status_code == 200
        html = page_resp.get_data(as_text=True)
        assert "<script>alert(1)</script>" not in html
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
        assert "/coding-practice" in html
        assert "no-store" in page_resp.headers.get("Cache-Control", "")

    # 3. Bob cannot read, spoof student_id, edit, or delete Alice's reflection
    with app.test_client() as bob_client:
        with bob_client.session_transaction() as sess:
            sess["user_id"] = "user-bob"

        assert bob_client.get(f"/api/reflections/{ref_id}").status_code == 403
        assert bob_client.put(f"/api/reflections/{ref_id}", json={"confidence_rating": 1}).status_code == 403
        assert bob_client.delete(f"/api/reflections/{ref_id}").status_code == 403
        assert bob_client.get(f"/api/applications/{alice_app}/reflections").status_code == 403
        assert bob_client.get("/api/reflections?student_id=user-alice").status_code == 403

        own_list = bob_client.get("/api/reflections")
        assert own_list.status_code == 200
        assert own_list.get_json()["summary"]["total_reflections"] == 0
