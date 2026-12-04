"""
Tests for Privacy-Friendly Daily Feature Usage Counters (#1151)
===============================================================
Covers:
1. Per-feature, per-day counter increments (`analysis_run`, `interview_started`, `tracker_added`, etc.).
2. Strict schema & row privacy guarantees: NO user IDs, student IDs, session IDs,
   IP addresses, fine-grained timestamps, or request content stored.
3. Opt-out setting (`FEATURE_USAGE_METRICS_ENABLED=false` and admin toggle)
   disabling counting completely.
4. Admin dashboard, JSON API, CSV export, opt-out toggle, reset endpoint, and 403 auth checks.
5. Public `/privacy` page documentation matching `FEATURE_CATALOG`.
"""

import sqlite3
from datetime import datetime, timezone

import pytest

import config
from db.migrations import run_migrations
from utils.feature_usage_service import (
    FEATURE_CATALOG,
    export_feature_usage_csv,
    get_feature_usage_summary,
    get_privacy_documented_counters,
    is_feature_usage_enabled,
    record_feature_usage,
    reset_feature_usage_counters,
    set_feature_usage_enabled,
)


@pytest.fixture
def isolated_usage_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "feature_usage_test.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    monkeypatch.setattr(config, "FEATURE_USAGE_METRICS_ENABLED", True)
    monkeypatch.delenv("FEATURE_USAGE_METRICS_ENABLED", raising=False)
    monkeypatch.delenv("FEATURE_USAGE_METRICS_OPT_OUT", raising=False)
    run_migrations(db_file)
    return db_file


@pytest.fixture
def client(isolated_usage_db):
    from app import app

    app.config["TESTING"] = True
    app.config.pop("FEATURE_USAGE_METRICS_ENABLED", None)
    with app.test_client() as test_client:
        yield test_client


class TestFeatureUsageCounterService:
    """Unit tests verifying daily counting, privacy isolation, and opt-out behavior."""

    def test_increments_per_feature_per_day_and_aggregates(self, isolated_usage_db):
        assert record_feature_usage("analysis_run", usage_date="2026-12-01", db_path=isolated_usage_db) is True
        assert record_feature_usage("analysis_run", usage_date="2026-12-01", db_path=isolated_usage_db) is True
        assert record_feature_usage("interview_started", usage_date="2026-12-01", db_path=isolated_usage_db) is True
        assert record_feature_usage("tracker_added", usage_date="2026-12-02", db_path=isolated_usage_db) is True

        summary = get_feature_usage_summary(days=7, end_date="2026-12-02", db_path=isolated_usage_db)
        assert summary["enabled"] is True
        assert summary["total_events"] == 4
        assert summary["totals_by_feature"]["analysis_run"] == 2
        assert summary["totals_by_feature"]["interview_started"] == 1
        assert summary["totals_by_feature"]["tracker_added"] == 1
        assert summary["dates"][-2:] == ["2026-12-01", "2026-12-02"]

        analysis_series = next(f for f in summary["features"] if f["feature_key"] == "analysis_run")
        assert analysis_series["daily_counts"][-2:] == [2, 0]

        tracker_series = next(f for f in summary["features"] if f["feature_key"] == "tracker_added")
        assert tracker_series["daily_counts"][-2:] == [0, 1]

    def test_schema_and_rows_contain_no_identifiers_or_content(self, isolated_usage_db):
        # Unknown/arbitrary strings (like user emails or resume content) are rejected cleanly
        assert record_feature_usage("student@college.edu", db_path=isolated_usage_db) is False
        assert record_feature_usage("resume text with PII 555-0199", db_path=isolated_usage_db) is False
        assert record_feature_usage("analysis_run", usage_date="2026-12-01", db_path=isolated_usage_db) is True

        conn = sqlite3.connect(isolated_usage_db)
        try:
            cols = [row[1].lower() for row in conn.execute("PRAGMA table_info(feature_usage_daily)").fetchall()]
            assert set(cols) == {"usage_date", "feature_key", "count"}

            forbidden_cols = {
                "user_id",
                "student_id",
                "session_id",
                "email",
                "username",
                "ip",
                "ip_address",
                "user_agent",
                "resume_text",
                "content",
                "payload",
            }
            assert not (set(cols) & forbidden_cols)

            rows = conn.execute("SELECT usage_date, feature_key, count FROM feature_usage_daily").fetchall()
            assert rows == [("2026-12-01", "analysis_run", 1)]
            for u_date, f_key, cnt in rows:
                assert len(u_date) == 10
                assert f_key in FEATURE_CATALOG
                assert isinstance(cnt, int)
        finally:
            conn.close()

    def test_opt_out_setting_disables_counting_completely(self, isolated_usage_db, monkeypatch):
        # 1. Admin/DB opt-out toggle stops all counting
        assert is_feature_usage_enabled(db_path=isolated_usage_db) is True
        set_feature_usage_enabled(False, db_path=isolated_usage_db)
        assert is_feature_usage_enabled(db_path=isolated_usage_db) is False
        assert record_feature_usage("analysis_run", usage_date="2026-12-01", db_path=isolated_usage_db) is False
        assert record_feature_usage("tracker_added", usage_date="2026-12-01", db_path=isolated_usage_db) is False

        conn = sqlite3.connect(isolated_usage_db)
        try:
            row_count = conn.execute("SELECT COUNT(*) FROM feature_usage_daily").fetchone()[0]
            assert row_count == 0
        finally:
            conn.close()

        # 2. Re-enable in DB, then force opt-out via deployment config / env var
        set_feature_usage_enabled(True, db_path=isolated_usage_db)
        monkeypatch.setattr(config, "FEATURE_USAGE_METRICS_ENABLED", False)
        assert is_feature_usage_enabled(db_path=isolated_usage_db) is False
        assert record_feature_usage("interview_started", usage_date="2026-12-01", db_path=isolated_usage_db) is False

        summary = get_feature_usage_summary(days=7, end_date="2026-12-01", db_path=isolated_usage_db)
        assert summary["enabled"] is False
        assert summary["total_events"] == 0

    def test_csv_export_and_reset(self, isolated_usage_db):
        record_feature_usage("coding_submitted", usage_date="2026-12-02", db_path=isolated_usage_db)
        csv_text = export_feature_usage_csv(days=7, end_date="2026-12-02", db_path=isolated_usage_db)
        assert "date,feature_key,feature_label,count" in csv_text
        assert "2026-12-02,coding_submitted,Coding Practice Submitted,1" in csv_text

        deleted = reset_feature_usage_counters(db_path=isolated_usage_db)
        assert deleted == 1
        assert get_feature_usage_summary(days=7, end_date="2026-12-02", db_path=isolated_usage_db)["total_events"] == 0


class TestFeatureUsageAdminAndPrivacyRoutes:
    """Integration tests covering tracker/interview/analysis routes, admin UI/API, and `/privacy`."""

    def test_admin_endpoints_require_authorization(self, client):
        assert client.get("/admin/feature-usage").status_code == 403
        assert client.get("/api/admin/feature-usage").status_code == 403
        assert client.get("/api/admin/feature-usage/settings").status_code == 403
        assert client.post("/api/admin/feature-usage/settings", json={"enabled": False}).status_code == 403
        assert client.post("/api/admin/feature-usage/clear").status_code == 403

    def test_tracker_add_and_admin_dashboard_store_no_user_identifiers(self, client, isolated_usage_db):
        secret_company = "SecretCorpUnique"
        secret_role = "ConfidentialRoleName"
        res = client.post(
            "/api/applications",
            json={
                "company_name": secret_company,
                "role_title": secret_role,
                "notes": "Private candidate note 999111",
            },
            headers={"X-Forwarded-For": "203.0.113.42", "User-Agent": "PrivateTestBrowser/1.0"},
        )
        assert res.status_code == 201

        today_str = datetime.now(timezone.utc).date().isoformat()
        admin_headers = {"X-Admin-Key": config.ADMIN_SECRET_KEY}

        api_resp = client.get("/api/admin/feature-usage?days=7", headers=admin_headers)
        assert api_resp.status_code == 200
        payload = api_resp.get_json()
        assert payload["success"] is True
        assert payload["totals_by_feature"]["tracker_added"] == 1
        assert today_str in payload["dates"]

        # Ensure zero sensitive request details ever leaked into feature_usage_daily
        conn = sqlite3.connect(isolated_usage_db)
        try:
            all_rows = conn.execute("SELECT usage_date, feature_key, count FROM feature_usage_daily").fetchall()
            serialized = repr(all_rows)
            for sensitive in (secret_company, secret_role, "203.0.113.42", "default_student", "Private candidate note"):
                assert sensitive not in serialized
        finally:
            conn.close()

        html_resp = client.get("/admin/feature-usage", headers=admin_headers)
        assert html_resp.status_code == 200
        html = html_resp.get_data(as_text=True)
        assert "Daily Counts per Feature" in html
        assert "Job Application Added" in html

    def test_opt_out_setting_via_admin_api_stops_route_counting(self, client):
        admin_headers = {"X-Admin-Key": config.ADMIN_SECRET_KEY}
        toggle_off = client.post(
            "/api/admin/feature-usage/settings",
            json={"enabled": False},
            headers=admin_headers,
        )
        assert toggle_off.status_code == 200
        assert toggle_off.get_json()["enabled"] is False

        # Trigger real features (tracker add & aptitude start) while opted out
        tracker_res = client.post(
            "/api/applications",
            json={"company_name": "Acme Inc", "role_title": "Intern"},
        )
        assert tracker_res.status_code == 201
        apt_res = client.post("/api/aptitude/start", json={"category": "all", "num_questions": 5})
        assert apt_res.status_code == 200

        usage_res = client.get("/api/admin/feature-usage?days=7", headers=admin_headers).get_json()
        assert usage_res["enabled"] is False
        assert usage_res["total_events"] == 0

    def test_privacy_page_documents_exact_counted_features(self, client):
        res = client.get("/privacy")
        assert res.status_code == 200
        html = res.get_data(as_text=True)
        assert "Anonymous Feature Usage Counters" in html
        assert "FEATURE_USAGE_METRICS_ENABLED=false" in html
        for item in get_privacy_documented_counters():
            assert item["feature_key"] in html
            assert item["label"] in html
