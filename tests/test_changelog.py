"""
Tests for In-App 'What's New' Changelog & Validation (#1150)
==============================================================
Covers:
1. Validation of `data/changelog.json` format, schema, dates, IDs, safe links, and newest-first order.
2. Per-user and session-based last-seen entry persistence (`changelog_user_state`).
3. New entries surfacing an unseen badge until opened/marked seen.
4. Accessible footer trigger & keyboard-accessible dialog markup (`role="dialog"`,
   `aria-modal="true"`, `aria-labelledby`, newest-first list, zero WCAG violations).
"""

import json
import sqlite3
from pathlib import Path

import pytest

import config
from db.migrations import run_migrations
from utils.changelog_service import (
    DEFAULT_CHANGELOG_PATH,
    DEFAULT_SCHEMA_PATH,
    get_last_seen_entry_id,
    get_whats_new_state,
    load_changelog_entries,
    mark_changelog_seen,
    validate_changelog_data,
    validate_changelog_file,
)


@pytest.fixture
def isolated_changelog_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "changelog_test.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    run_migrations(db_file)
    return db_file


@pytest.fixture
def client(isolated_changelog_db):
    from app import app

    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


class TestChangelogDataValidation:
    """Validates `data/changelog.json` in CI and tests malformed inputs."""

    def test_repository_changelog_json_is_valid_and_newest_first(self):
        ok, errors = validate_changelog_file(DEFAULT_CHANGELOG_PATH, DEFAULT_SCHEMA_PATH)
        assert ok is True, f"data/changelog.json failed validation: {errors}"

        entries = load_changelog_entries(DEFAULT_CHANGELOG_PATH)
        assert len(entries) >= 3
        dates = [e["date"] for e in entries]
        assert dates == sorted(dates, reverse=True)

    def test_rejects_malformed_dates_duplicate_ids_and_unsafe_links(self):
        bad_payload = {
            "version": "1.0",
            "entries": [
                {
                    "id": "dup-id",
                    "date": "2026-02-30",
                    "title": "Bad calendar date entry",
                    "category": "New Feature",
                    "summary": "This summary is long enough to validate.",
                    "link": "javascript:alert(1)",
                },
                {
                    "id": "dup-id",
                    "date": "2026-12-01",
                    "title": "Out of order entry",
                    "category": "InvalidCategory",
                    "summary": "This summary is also long enough to validate.",
                },
            ],
        }
        ok, errors = validate_changelog_data(bad_payload)
        assert ok is False
        joined = "\n".join(errors)
        assert "not a valid calendar date" in joined
        assert "Duplicate entry id" in joined
        assert "category" in joined
        assert "link" in joined

    def test_loader_sorts_entries_newest_first(self, tmp_path):
        custom_file = tmp_path / "changelog.json"
        custom_file.write_text(
            json.dumps({
                "version": "1.0",
                "entries": [
                    {
                        "id": "older-entry",
                        "date": "2026-10-01",
                        "title": "Older Release",
                        "category": "Fix",
                        "summary": "Fixed date parsing issue on older resumes.",
                    },
                    {
                        "id": "newest-entry",
                        "date": "2026-12-02",
                        "title": "Newest Release",
                        "category": "New Feature",
                        "summary": "Added in-app changelog modal with unseen badge.",
                    },
                ],
            }),
            encoding="utf-8",
        )
        entries = load_changelog_entries(custom_file)
        assert [e["id"] for e in entries] == ["newest-entry", "older-entry"]


class TestWhatsNewUserStateService:
    """Verifies per-user persistence and unseen badge count calculation."""

    def test_unseen_badge_clears_after_mark_seen_and_isolates_users(self, isolated_changelog_db, tmp_path):
        changelog_file = tmp_path / "changelog.json"
        changelog_file.write_text(
            json.dumps({
                "version": "1.0",
                "entries": [
                    {
                        "id": "release-2",
                        "date": "2026-12-02",
                        "title": "Second Release Feature",
                        "category": "New Feature",
                        "summary": "Added a second helpful feature for students.",
                    },
                    {
                        "id": "release-1",
                        "date": "2026-11-15",
                        "title": "First Release Feature",
                        "category": "Improvement",
                        "summary": "Improved placement dashboard performance and layout.",
                    },
                ],
            }),
            encoding="utf-8",
        )

        # User A initially has all entries unseen
        state_a_before = get_whats_new_state(
            user_id="student_alpha",
            changelog_path=changelog_file,
            db_path=isolated_changelog_db,
        )
        assert state_a_before["has_unseen"] is True
        assert state_a_before["unseen_count"] == 2
        assert state_a_before["latest_entry_id"] == "release-2"

        # Mark seen for User A
        saved = mark_changelog_seen(
            user_id="student_alpha",
            changelog_path=changelog_file,
            db_path=isolated_changelog_db,
        )
        assert saved == "release-2"
        assert get_last_seen_entry_id(user_id="student_alpha", db_path=isolated_changelog_db) == "release-2"

        state_a_after = get_whats_new_state(
            user_id="student_alpha",
            changelog_path=changelog_file,
            db_path=isolated_changelog_db,
        )
        assert state_a_after["has_unseen"] is False
        assert state_a_after["unseen_count"] == 0

        # User B still has unseen entries
        state_b = get_whats_new_state(
            user_id="student_beta",
            changelog_path=changelog_file,
            db_path=isolated_changelog_db,
        )
        assert state_b["has_unseen"] is True
        assert state_b["unseen_count"] == 2

        # Adding a brand-new release resurfaces badge (count=1) only for new item
        changelog_file.write_text(
            json.dumps({
                "version": "1.0",
                "entries": [
                    {
                        "id": "release-3",
                        "date": "2026-12-03",
                        "title": "Third Release Feature",
                        "category": "New Feature",
                        "summary": "Launched interview flashcard deck and quiz mode.",
                    },
                    {
                        "id": "release-2",
                        "date": "2026-12-02",
                        "title": "Second Release Feature",
                        "category": "New Feature",
                        "summary": "Added a second helpful feature for students.",
                    },
                    {
                        "id": "release-1",
                        "date": "2026-11-15",
                        "title": "First Release Feature",
                        "category": "Improvement",
                        "summary": "Improved placement dashboard performance and layout.",
                    },
                ],
            }),
            encoding="utf-8",
        )
        state_a_new = get_whats_new_state(
            user_id="student_alpha",
            changelog_path=changelog_file,
            db_path=isolated_changelog_db,
        )
        assert state_a_new["has_unseen"] is True
        assert state_a_new["unseen_count"] == 1
        assert state_a_new["entries"][0]["is_unseen"] is True
        assert state_a_new["entries"][1]["is_unseen"] is False

    def test_session_fallback_for_guest_visitors(self, isolated_changelog_db):
        guest_session = {}
        state1 = get_whats_new_state(session=guest_session, changelog_path=DEFAULT_CHANGELOG_PATH)
        assert state1["has_unseen"] is True

        mark_changelog_seen(session=guest_session, changelog_path=DEFAULT_CHANGELOG_PATH)
        state2 = get_whats_new_state(session=guest_session, changelog_path=DEFAULT_CHANGELOG_PATH)
        assert state2["has_unseen"] is False
        assert state2["unseen_count"] == 0


class TestWhatsNewRoutesAndAccessibility:
    """Integration tests verifying footer badge, modal markup, accessibility, and endpoints."""

    def test_home_footer_shows_unseen_badge_and_accessible_dialog(self, client):
        from utils.accessibility_audit import audit_html_accessibility

        res = client.get("/")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        assert 'id="whatsNewTriggerBtn"' in html
        assert 'id="whatsNewModal"' in html
        assert 'role="dialog"' in html
        assert 'aria-modal="true"' in html
        assert 'aria-labelledby="whatsNewModalTitle"' in html

        entries = load_changelog_entries(DEFAULT_CHANGELOG_PATH)
        assert entries[0]["title"] in html
        # Confirm newest entry renders before oldest entry in HTML
        assert html.index(entries[0]["title"]) < html.index(entries[-1]["title"])

        violations = audit_html_accessibility(html, page_name="/")
        assert not violations, f"Accessibility violations found: {violations}"

    def test_mark_seen_api_hides_unseen_badge_per_user(self, client):
        with client.session_transaction() as sess:
            sess["user_id"] = "changelog_student_1"

        api_before = client.get("/api/changelog")
        assert api_before.status_code == 200
        data_before = api_before.get_json()
        assert data_before["has_unseen"] is True
        assert data_before["unseen_count"] >= 1

        mark_res = client.post("/api/changelog/seen", json={})
        assert mark_res.status_code == 200
        mark_data = mark_res.get_json()
        assert mark_data["success"] is True
        assert mark_data["has_unseen"] is False
        assert mark_data["unseen_count"] == 0

        api_after = client.get("/api/changelog")
        assert api_after.get_json()["has_unseen"] is False

        home_after = client.get("/")
        html_after = home_after.get_data(as_text=True)
        assert 'data-unseen-count="0"' in html_after
