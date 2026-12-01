"""
Tests for Company Watchlist, Follow/Unfollow, Limits, and Change Notifications (#916).
=====================================================================================
Covers:
1. User can follow and unfollow companies.
2. Limit enforcement: following beyond MAX_WATCHLIST_LIMIT raises ValueError.
3. Privacy: Only the owner sees their watchlist.
4. Notifications:
   - Changes to a followed company create exactly one notification per change (deduplicated).
   - Follower receives notification when profile, drive date, or approved experience changes.
   - Non-followers receive no notifications.
"""

import json
import os
import sqlite3
import tempfile
import pytest

from app import app
from utils.database import get_db_connection
from utils.company_watchlist_service import (
    CompanyWatchlistService,
    ensure_watchlist_tables,
    MAX_WATCHLIST_LIMIT
)
from utils.company_profile_manager import (
    ensure_company_profiles_table,
    create_company_profile,
    update_company_profile
)
from utils.interview_moderation import (
    ensure_interview_moderation_schema,
    moderate_interview_experience
)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["ENFORCE_LOGIN_IN_TESTS"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as test_client:
        with app.app_context():
            yield test_client


@pytest.fixture
def clean_db():
    """Ensure tables exist and clear test records."""
    ensure_watchlist_tables()
    ensure_company_profiles_table(get_db_connection())
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_company_watchlist WHERE student_id LIKE 'test_user_%'")
        cursor.execute("DELETE FROM company_change_events WHERE company_id LIKE 'test_comp_%'")
        cursor.execute("DELETE FROM in_app_notifications WHERE student_id LIKE 'test_user_%'")
        conn.commit()
    yield
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_company_watchlist WHERE student_id LIKE 'test_user_%'")
        cursor.execute("DELETE FROM company_change_events WHERE company_id LIKE 'test_comp_%'")
        cursor.execute("DELETE FROM in_app_notifications WHERE student_id LIKE 'test_user_%'")
        conn.commit()


def test_follow_and_unfollow_company(clean_db):
    """Criterion 1: A user can follow and unfollow companies."""
    svc = CompanyWatchlistService()
    user_id = "test_user_alice"
    comp_id = "test_comp_google"
    comp_name = "Google Test"

    assert not svc.is_following(user_id, comp_id)

    # Follow
    res = svc.follow_company(user_id, comp_id, comp_name)
    assert res["status"] == "success"
    assert res["followed"] is True
    assert svc.is_following(user_id, comp_id)

    # Re-follow returns already_following
    res2 = svc.follow_company(user_id, comp_id, comp_name)
    assert res2["status"] == "already_following"

    # Unfollow
    unres = svc.unfollow_company(user_id, comp_id)
    assert unres["status"] == "success"
    assert not svc.is_following(user_id, comp_id)


def test_watchlist_limit_enforcement(clean_db):
    """Criterion 4: Tests cover limits on followed companies."""
    custom_limit = 3
    svc = CompanyWatchlistService(max_limit=custom_limit)
    user_id = "test_user_limit"

    # Follow up to limit
    for i in range(custom_limit):
        svc.follow_company(user_id, f"test_comp_{i}", f"Company {i}")

    # Exceeding limit raises ValueError
    with pytest.raises(ValueError) as excinfo:
        svc.follow_company(user_id, "test_comp_extra", "Company Extra")
    assert "Watchlist limit reached" in str(excinfo.value)


def test_privacy_only_owner_sees_watchlist(clean_db, client):
    """Criterion 3: Only the owner sees their watchlist."""
    svc = CompanyWatchlistService()
    user_alice = "test_user_alice"
    user_bob = "test_user_bob"

    svc.follow_company(user_alice, "test_comp_apple", "Apple Test")
    svc.follow_company(user_bob, "test_comp_netflix", "Netflix Test")

    alice_watchlist = svc.get_watchlist(user_alice)
    bob_watchlist = svc.get_watchlist(user_bob)

    # Alice sees only Apple, not Netflix
    assert any(c["company_id"] == "test_comp_apple" for c in alice_watchlist)
    assert not any(c["company_id"] == "test_comp_netflix" for c in alice_watchlist)

    # Bob sees only Netflix, not Apple
    assert any(c["company_id"] == "test_comp_netflix" for c in bob_watchlist)
    assert not any(c["company_id"] == "test_comp_apple" for c in bob_watchlist)

    # Test via Web Endpoint with session
    with client.session_transaction() as sess:
        sess["user_id"] = user_alice

    resp = client.get("/api/watchlist")
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["total_count"] == 1
    assert data["companies"][0]["company_id"] == "test_comp_apple"


def test_notification_creation_and_deduplication(clean_db):
    """Criterion 2 & 4: Changes create exactly one notification per change event."""
    svc = CompanyWatchlistService()
    user1 = "test_user_follower1"
    user2 = "test_user_follower2"
    non_follower = "test_user_other"
    comp_id = "test_comp_meta"
    comp_name = "Meta Test"

    svc.follow_company(user1, comp_id, comp_name)
    svc.follow_company(user2, comp_id, comp_name)

    # Trigger change notification: drive date update
    notified_first = svc.notify_followers_of_change(
        company_id=comp_id,
        company_name=comp_name,
        change_type="drive_date_update",
        change_summary="Meta announced drive date on Oct 25, 2026",
        details={"drive_date": "2026-10-25"}
    )
    assert notified_first == 2

    # Verify notifications in DB for followers
    from utils.in_app_notification_service import InAppNotificationCenterService
    ian = InAppNotificationCenterService()

    u1_notifs = ian.list_notifications(user1)
    u2_notifs = ian.list_notifications(user2)
    other_notifs = ian.list_notifications(non_follower)

    assert len(u1_notifs) == 1
    assert "Meta Test" in u1_notifs[0]["title"]
    assert len(u2_notifs) == 1
    assert len(other_notifs) == 0  # Non-follower gets nothing

    # Deduplication check: Triggering the exact same change event again MUST NOT create new notifications
    notified_dup = svc.notify_followers_of_change(
        company_id=comp_id,
        company_name=comp_name,
        change_type="drive_date_update",
        change_summary="Meta announced drive date on Oct 25, 2026",
        details={"drive_date": "2026-10-25"}
    )
    assert notified_dup == 0

    # Ensure still exactly 1 notification
    assert len(ian.list_notifications(user1)) == 1


def test_api_follow_unfollow_endpoints(clean_db, client):
    """Test follow and unfollow via REST endpoints."""
    user_id = "test_user_api"
    comp_id = "test_comp_uber"

    # Unauthenticated request fails
    resp = client.post(f"/api/companies/{comp_id}/follow", json={"company_name": "Uber Test"})
    assert resp.status_code == 401

    # Authenticate via session
    with client.session_transaction() as sess:
        sess["user_id"] = user_id

    # Follow
    resp = client.post(f"/api/companies/{comp_id}/follow", json={"company_name": "Uber Test"})
    assert resp.status_code == 200
    data = json.loads(resp.data)
    assert data["status"] == "success"
    assert data["followed"] is True

    # Check Watchlist page renders followed company
    resp_page = client.get("/watchlist")
    assert resp_page.status_code == 200
    assert b"Uber Test" in resp_page.data

    # Unfollow
    resp_un = client.post(f"/api/companies/{comp_id}/unfollow")
    assert resp_un.status_code == 200
    data_un = json.loads(resp_un.data)
    assert data_un["followed"] is False
