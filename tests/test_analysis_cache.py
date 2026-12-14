import sqlite3
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from agents.coordinator import CoordinatorAgent
from app import app
from config import Config
from utils.analysis_cache import (
    build_analysis_cache_key,
    get_cached_analysis,
    set_cached_analysis,
)


@pytest.fixture
def isolated_cache_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_cache.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        monkeypatch.setattr(Config, "ANALYSIS_CACHE_ENABLED", True)
        monkeypatch.setattr(Config, "ANALYSIS_CACHE_TTL_SECONDS", 3600)
        monkeypatch.setattr(Config, "PROMPT_VERSION", "v1.0.0")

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
        yield str(db_path)


def test_cache_key_changes_with_text_options_and_prompt_version():
    base_key = build_analysis_cache_key(
        user_id="user-1",
        extracted_text="Python Developer with Flask experience",
        selected_options={"company": "Google", "role": "SDE"},
        prompt_version="v1.0",
    )
    diff_text_key = build_analysis_cache_key(
        user_id="user-1",
        extracted_text="Java Developer with Spring Boot experience",
        selected_options={"company": "Google", "role": "SDE"},
        prompt_version="v1.0",
    )
    diff_options_key = build_analysis_cache_key(
        user_id="user-1",
        extracted_text="Python Developer with Flask experience",
        selected_options={"company": "Amazon", "role": "SDE"},
        prompt_version="v1.0",
    )
    diff_prompt_key = build_analysis_cache_key(
        user_id="user-1",
        extracted_text="Python Developer with Flask experience",
        selected_options={"company": "Google", "role": "SDE"},
        prompt_version="v2.0",
    )
    diff_user_key = build_analysis_cache_key(
        user_id="user-2",
        extracted_text="Python Developer with Flask experience",
        selected_options={"company": "Google", "role": "SDE"},
        prompt_version="v1.0",
    )

    assert len({base_key, diff_text_key, diff_options_key, diff_prompt_key, diff_user_key}) == 5


def test_cache_never_shares_entries_between_different_users(isolated_cache_db):
    resume = "Student A resume text with Python and SQL"
    options = {"company_name": "Google", "target_role": "SDE"}

    set_cached_analysis(
        user_id="user-alice",
        extracted_text=resume,
        selected_options=options,
        result_payload={"ats_score": 88, "owner": "alice"},
        db_path=isolated_cache_db,
    )

    alice_hit = get_cached_analysis(
        user_id="user-alice",
        extracted_text=resume,
        selected_options=options,
        db_path=isolated_cache_db,
    )
    assert alice_hit is not None
    assert alice_hit["_cache"]["hit"] is True
    assert alice_hit["ats_score"] == 88

    bob_hit = get_cached_analysis(
        user_id="user-bob",
        extracted_text=resume,
        selected_options=options,
        db_path=isolated_cache_db,
    )
    assert bob_hit is None


def test_cache_expires_after_ttl(isolated_cache_db):
    resume = "Short TTL resume text"
    options = {"company_name": "Microsoft"}

    set_cached_analysis(
        user_id="user-ttl",
        extracted_text=resume,
        selected_options=options,
        result_payload={"ats_score": 79},
        ttl_seconds=1,
        db_path=isolated_cache_db,
    )

    assert (
        get_cached_analysis(
            user_id="user-ttl",
            extracted_text=resume,
            selected_options=options,
            db_path=isolated_cache_db,
        )
        is not None
    )

    time.sleep(1.15)

    assert (
        get_cached_analysis(
            user_id="user-ttl",
            extracted_text=resume,
            selected_options=options,
            db_path=isolated_cache_db,
        )
        is None
    )


def test_cache_auto_invalidates_when_prompt_version_changes(isolated_cache_db, monkeypatch):
    resume = "Versioned prompt resume text"
    options = {"company_name": "Adobe"}

    monkeypatch.setattr(Config, "PROMPT_VERSION", "v1.0.0")
    set_cached_analysis(
        user_id="user-ver",
        extracted_text=resume,
        selected_options=options,
        result_payload={"ats_score": 82},
        db_path=isolated_cache_db,
    )

    assert (
        get_cached_analysis(
            user_id="user-ver",
            extracted_text=resume,
            selected_options=options,
            db_path=isolated_cache_db,
        )
        is not None
    )

    monkeypatch.setattr(Config, "PROMPT_VERSION", "v2.0.0")
    invalidated = get_cached_analysis(
        user_id="user-ver",
        extracted_text=resume,
        selected_options=options,
        db_path=isolated_cache_db,
    )
    assert invalidated is None


def test_coordinator_and_regenerate_endpoint_bypass_cache(isolated_cache_db):
    coordinator = CoordinatorAgent()
    resume = "Backend engineer resume with FastAPI and PostgreSQL"
    options = {"company_name": "Flipkart", "target_role": "SDE-1", "job_description": "Backend role"}

    with patch(
        "agents.coordinator.generate_structured_json",
        side_effect=[
            {"ats_score": 80, "run": 1},
            {"ats_score": 92, "run": 2},
        ],
    ) as mock_ai:
        res1 = coordinator.run(user_id="user-regen", resume_text=resume, selected_options=options)
        assert res1["run"] == 1
        assert res1["_cache"]["hit"] is False
        assert mock_ai.call_count == 1

        res2 = coordinator.run(user_id="user-regen", resume_text=resume, selected_options=options)
        assert res2["run"] == 1
        assert res2["_cache"]["hit"] is True
        assert mock_ai.call_count == 1

        res3 = coordinator.run(
            user_id="user-regen",
            resume_text=resume,
            selected_options=options,
            bypass_cache=True,
        )
        assert res3["run"] == 2
        assert res3["_cache"]["hit"] is False
        assert mock_ai.call_count == 2
