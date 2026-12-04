"""
Unit and integration tests for Issue #923:
- Configurable daily limits for expensive AI operations (analysis, interview evaluation, summaries).
- Per-user daily tracking with reset at midnight in configured timezone.
- Fixed clock testing advancing across midnight.
- Admin limit overrides and reset with audit logging.
- UI remaining usage indicator and 429 friendly messages.
"""

from datetime import datetime, timedelta
import json
import os
import shutil
import tempfile
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo
import pytest

import config
from utils.daily_quota_service import (
    DailyQuotaService,
    get_current_date_and_reset_time,
    OP_ANALYSIS,
    OP_INTERVIEW_EVAL,
    OP_SUMMARY
)


class FixedClock:
    """Controllable deterministic fixed clock for testing."""

    def __init__(self, start_dt: datetime):
        self._current_dt = start_dt

    def now(self) -> datetime:
        return self._current_dt

    def advance(self, seconds: float = 0, hours: float = 0, days: float = 0):
        self._current_dt += timedelta(seconds=seconds, hours=hours, days=days)


@pytest.fixture
def test_db_path(monkeypatch):
    temp_dir = tempfile.mkdtemp(prefix="test_quota_db_")
    db_file = os.path.join(temp_dir, "test_quota.db")
    monkeypatch.setattr(config, "DATABASE_PATH", db_file)
    from utils.database import init_db
    init_db()
    yield db_file
    shutil.rmtree(temp_dir, ignore_errors=True)


class TestDailyQuotaServiceWithFixedClock:
    """Verifies that daily quota limits apply per user, reset at midnight, and support fixed clock."""

    def test_daily_quota_enforcement_and_exhaustion(self, test_db_path, monkeypatch):
        monkeypatch.setattr(config, "TIMEZONE", "Asia/Kolkata")
        tz = ZoneInfo("Asia/Kolkata")
        # Start at 2026-11-30 14:00:00 (afternoon)
        clock = FixedClock(datetime(2026, 11, 30, 14, 0, 0, tzinfo=tz))

        service = DailyQuotaService()
        user_id = "student_alpha_1"

        # Check initial status
        status = service.get_quota_status(user_id=user_id, operation=OP_ANALYSIS, now_dt=clock.now())
        assert status["limit"] == 10
        assert status["used"] == 0
        assert status["remaining"] == 10
        assert status["allowed"] is True
        assert status["usage_date"] == "2026-11-30"

        # Consume 9 analyses
        for i in range(9):
            allowed, st = service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())
            assert allowed is True
            assert st["used"] == i + 1
            assert st["remaining"] == 10 - (i + 1)

        # Consume the 10th analysis
        allowed, st = service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())
        assert allowed is True
        assert st["used"] == 10
        assert st["remaining"] == 0

        # Attempt 11th analysis - should be blocked
        allowed, st = service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())
        assert allowed is False
        assert st["used"] == 10
        assert st["remaining"] == 0
        assert st["allowed"] is False

    def test_quota_resets_at_midnight_in_configured_timezone(self, test_db_path, monkeypatch):
        monkeypatch.setattr(config, "TIMEZONE", "Asia/Kolkata")
        tz = ZoneInfo("Asia/Kolkata")
        # 2026-11-30 23:55:00 (5 minutes before midnight)
        clock = FixedClock(datetime(2026, 11, 30, 23, 55, 0, tzinfo=tz))

        service = DailyQuotaService()
        user_id = "student_midnight_test"

        # Consume all 10 analysis slots
        for _ in range(10):
            service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())

        # Verify exhausted
        allowed, st = service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())
        assert allowed is False
        assert st["remaining"] == 0

        # Advance fixed clock by 6 minutes -> 2026-12-01 00:01:00 (next calendar day)
        clock.advance(seconds=360)

        # Quota must automatically reset for the new day
        st_new_day = service.get_quota_status(user_id=user_id, operation=OP_ANALYSIS, now_dt=clock.now())
        assert st_new_day["usage_date"] == "2026-12-01"
        assert st_new_day["used"] == 0
        assert st_new_day["remaining"] == 10
        assert st_new_day["allowed"] is True

        # Operations should succeed on the new day
        allowed, st_consume = service.consume_quota(user_id=user_id, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())
        assert allowed is True
        assert st_consume["used"] == 1
        assert st_consume["remaining"] == 9

    def test_independent_operation_quotas_and_per_user_isolation(self, test_db_path, monkeypatch):
        monkeypatch.setattr(config, "TIMEZONE", "Asia/Kolkata")
        tz = ZoneInfo("Asia/Kolkata")
        clock = FixedClock(datetime(2026, 11, 30, 10, 0, 0, tzinfo=tz))

        service = DailyQuotaService()
        user_a = "student_alice"
        user_b = "student_bob"

        # User A exhausts analysis
        for _ in range(10):
            service.consume_quota(user_id=user_a, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())

        # User A's interview_eval must still be available (independent operations)
        status_eval = service.get_quota_status(user_id=user_a, operation=OP_INTERVIEW_EVAL, now_dt=clock.now())
        assert status_eval["limit"] == 30
        assert status_eval["remaining"] == 30
        assert status_eval["allowed"] is True

        # User B's analysis quota must not be affected by User A (per-user isolation)
        status_b = service.get_quota_status(user_id=user_b, operation=OP_ANALYSIS, now_dt=clock.now())
        assert status_b["limit"] == 10
        assert status_b["remaining"] == 10
        assert status_b["allowed"] is True


class TestAdminQuotaOverridesAndAuditLogs:
    """Verifies that administrators can raise or reset limits with immutable audit trail."""

    def test_admin_override_limit_with_audit_log(self, test_db_path):
        service = DailyQuotaService()
        admin_id = "placement_director_01"
        target_user = "student_special_grant"

        # Check default limit
        assert service.get_configured_limit(OP_ANALYSIS, user_id=target_user) == 10

        # Admin raises limit to 25
        res = service.set_user_limit_override(
            admin_id=admin_id,
            target_user_id=target_user,
            operation=OP_ANALYSIS,
            custom_limit=25,
            reason="Approved for capstone placement sprint"
        )
        assert res["success"] is True
        assert res["limit"] == 25

        # Check that new limit applies to target user
        assert service.get_configured_limit(OP_ANALYSIS, user_id=target_user) == 25

        # Other users still have default limit
        assert service.get_configured_limit(OP_ANALYSIS, user_id="student_other") == 10

        # Verify audit log was recorded
        logs = service.get_audit_logs(target_user_id=target_user)
        assert len(logs) == 1
        assert logs[0]["admin_id"] == admin_id
        assert logs[0]["action"] == "OVERRIDE_LIMIT"
        assert logs[0]["operation"] == OP_ANALYSIS
        assert logs[0]["new_value"] == "25"
        assert logs[0]["details"]["reason"] == "Approved for capstone placement sprint"

    def test_admin_reset_daily_usage_with_audit_log(self, test_db_path, monkeypatch):
        tz = ZoneInfo("Asia/Kolkata")
        clock = FixedClock(datetime(2026, 11, 30, 15, 0, 0, tzinfo=tz))
        service = DailyQuotaService()

        target_user = "student_to_reset"
        admin_id = "officer_jane"

        # User exhausts all 10 analysis calls
        for _ in range(10):
            service.consume_quota(user_id=target_user, operation=OP_ANALYSIS, cost=1, now_dt=clock.now())

        st = service.get_quota_status(user_id=target_user, operation=OP_ANALYSIS, now_dt=clock.now())
        assert st["remaining"] == 0
        assert st["allowed"] is False

        # Admin resets usage for today
        reset_res = service.reset_user_daily_usage(
            admin_id=admin_id,
            target_user_id=target_user,
            operation=OP_ANALYSIS,
            reason="Technical glitch during interview, resetting quota",
            now_dt=clock.now()
        )
        assert reset_res["success"] is True

        # Counter is now 0, full quota restored
        st_after = service.get_quota_status(user_id=target_user, operation=OP_ANALYSIS, now_dt=clock.now())
        assert st_after["used"] == 0
        assert st_after["remaining"] == 10
        assert st_after["allowed"] is True

        # Verify audit log was recorded
        logs = service.get_audit_logs(target_user_id=target_user)
        assert len(logs) >= 1
        reset_log = [l for l in logs if l["action"] == "RESET_USAGE"][0]
        assert reset_log["admin_id"] == admin_id
        assert reset_log["previous_value"] == "10"
        assert reset_log["new_value"] == "0"
        assert "Technical glitch" in reset_log["details"]["reason"]


class TestRateLimiterIntegrationWithDailyQuota:
    """Verifies that rate_limit decorator throttles when daily quota is exhausted and returns friendly messages."""

    def test_decorator_throttles_when_daily_quota_exhausted_json(self, client, monkeypatch, test_db_path):
        from utils.daily_quota_service import daily_quota_service
        from app import app
        app.config["WTF_CSRF_ENABLED"] = False

        user_id = "api_student_quota_test"
        # Exhaust user's daily analysis quota
        for _ in range(10):
            daily_quota_service.consume_quota(user_id=user_id, operation=OP_ANALYSIS)

        # Log in as user
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["role"] = "student"

        # Call an endpoint guarded by @rate_limit(scope="analyze", is_api=True)
        resp = client.post(
            "/api/analysis/start",
            data={
                "resume_text": "Experienced Python Developer with expertise in Flask, SQL, Docker, APIs and testing. " * 5,
                "company": "Google",
                "job_description": "Software engineer role",
                "privacy_consent": "true"
            },
            headers={"Accept": "application/json"}
        )

        assert resp.status_code == 429
        data = resp.get_json()
        assert data["error"] == "Daily Quota Exceeded"
        assert "reached your daily limit" in data["message"]
        assert "Daily quota resets at midnight" in data["message"]
        assert resp.headers.get("X-Daily-Limit") == "10"
        assert resp.headers.get("X-Daily-Remaining") == "0"


class TestAdminQuotaEndpoints:
    """Verifies the REST API endpoints in routes/admin.py for quota management."""

    def test_admin_api_override_and_reset(self, client, test_db_path):
        from app import app
        app.config["WTF_CSRF_ENABLED"] = False
        target_user = "endpoint_test_student"
        admin_key = config.ADMIN_SECRET_KEY

        # 1. Get initial quotas
        resp = client.get(f"/api/admin/quotas?user_id={target_user}", headers={"X-Admin-Key": admin_key})
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["success"] is True
        assert data["quotas"]["analysis"]["limit"] == 10

        # 2. Override limit to 35
        override_resp = client.post(
            "/api/admin/quotas/override",
            json={"user_id": target_user, "operation": "analysis", "limit": 35, "reason": "Granted extra credits"},
            headers={"X-Admin-Key": admin_key}
        )
        assert override_resp.status_code == 200
        assert override_resp.get_json()["limit"] == 35

        # 3. Check updated limit via GET
        check_resp = client.get(f"/api/admin/quotas?user_id={target_user}", headers={"X-Admin-Key": admin_key})
        assert check_resp.get_json()["quotas"]["analysis"]["limit"] == 35

        # 4. Reset usage
        reset_resp = client.post(
            "/api/admin/quotas/reset",
            json={"user_id": target_user, "operation": "analysis", "reason": "Reset by coordinator"},
            headers={"X-Admin-Key": admin_key}
        )
        assert reset_resp.status_code == 200
        assert reset_resp.get_json()["success"] is True

        # 5. Fetch audit logs
        audit_resp = client.get(f"/api/admin/quotas/audit-logs?user_id={target_user}", headers={"X-Admin-Key": admin_key})
        assert audit_resp.status_code == 200
        audit_data = audit_resp.get_json()
        assert audit_data["count"] >= 2
        actions = [log["action"] for log in audit_data["logs"]]
        assert "OVERRIDE_LIMIT" in actions
        assert "RESET_USAGE" in actions
