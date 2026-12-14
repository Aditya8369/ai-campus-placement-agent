import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from app import app
from config import Config
from utils.database import get_analysis_by_id, list_recent_analyses, save_analysis
from utils.demo_manager import (
    DEMO_USER_ID,
    DemoResetEnvironmentError,
    main as demo_cli_main,
    reset_demo_data,
)


@pytest.fixture
def isolated_env_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_demo_isolation.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        monkeypatch.setenv("APP_ENV", "testing")
        monkeypatch.setenv("ALLOW_DEMO_RESET", "true")

        conn = sqlite3.connect(str(db_path))
        conn.execute(
            """
            CREATE TABLE analyses (
                id TEXT PRIMARY KEY,
                company_name TEXT,
                target_role TEXT,
                resume_text TEXT,
                job_description TEXT,
                result_json TEXT,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT
            )
            """
        )
        conn.commit()
        conn.close()

        # Seed a real user analysis record that must NEVER be altered or deleted
        save_analysis(
            analysis_id="real-student-analysis-999",
            company_name="Microsoft",
            target_role="Software Engineer",
            resume_text="Real student resume content",
            job_description="Real Microsoft SDE JD",
            result_payload={"ats_score": 91},
            is_demo=False,
        )

        yield str(db_path)


def test_reset_demo_creates_fresh_account_and_reports_without_touching_real_data(isolated_env_db):
    summary = reset_demo_data(db_path=isolated_env_db)

    assert summary["success"] is True
    assert summary["created_demo_account"]["id"] == DEMO_USER_ID
    assert "demo-sample-analysis" in summary["created_demo_report_ids"]
    assert summary["preserved_real_analyses_count"] == 1

    # Verify demo report exists and is tagged as demo
    demo_report = get_analysis_by_id("demo-sample-analysis")
    assert demo_report is not None
    assert demo_report["is_demo"] == 1
    assert demo_report["result"]["is_demo"] is True

    # Verify real user record is completely intact
    real_report = get_analysis_by_id("real-student-analysis-999")
    assert real_report is not None
    assert real_report["company_name"] == "Microsoft"
    assert real_report["result"]["ats_score"] == 91

    # Verify real user history listing excludes demo reports by default
    history = list_recent_analyses(include_demo=False)
    history_ids = [item["id"] for item in history]
    assert "real-student-analysis-999" in history_ids
    assert "demo-sample-analysis" not in history_ids


def test_reset_demo_is_idempotent_across_repeated_runs(isolated_env_db):
    first = reset_demo_data(db_path=isolated_env_db)
    assert first["deleted_demo_reports"] == 0

    second = reset_demo_data(db_path=isolated_env_db)
    assert second["deleted_demo_accounts"] == 1
    assert second["deleted_demo_reports"] == len(first["created_demo_report_ids"])
    assert second["preserved_real_analyses_count"] == 1


def test_reset_demo_refuses_to_run_in_production_environment(isolated_env_db, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FLASK_ENV", "production")

    with pytest.raises(DemoResetEnvironmentError, match="Refusing to run demo reset"):
        reset_demo_data(db_path=isolated_env_db)

    # CLI exit code must be non-zero in production
    exit_code = demo_cli_main(["--db-path", isolated_env_db])
    assert exit_code == 1

    # HTTP dev route must return 403 Forbidden in production
    app.config["TESTING"] = False
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()
    resp = client.post("/api/dev/reset-demo")
    assert resp.status_code == 403
    assert resp.get_json()["success"] is False


def test_flask_cli_reset_demo_command(isolated_env_db):
    runner = app.test_cli_runner()
    result = runner.invoke(args=["reset-demo", "--db-path", isolated_env_db])
    assert result.exit_code == 0
    assert "Demo data reset complete" in result.output
    assert "preserved 1 real user analyses" in result.output
