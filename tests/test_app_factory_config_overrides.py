"""
Tests for configuration override ordering in the create_app() factory (#949)
============================================================================
Validates:
1. SECRET_KEY overrides reach app.secret_key
2. MAX_CONTENT_LENGTH overrides reach the Flask config
3. A SESSION_TIMEOUT_SECONDS override is not stranded behind a
   PERMANENT_SESSION_LIFETIME derived before the override was applied
4. A DATABASE_PATH override is the path handed to the schema initializer
5. Defaults are unchanged when no override is supplied
"""

from datetime import timedelta

import pytest

import config
import routes
from routes import create_app


@pytest.fixture(autouse=True)
def captured_database_paths(monkeypatch):
    """Keeps create_app() off the real database and records the path it receives."""
    calls = []

    def fake_initialize_database(db_path=None):
        calls.append(db_path)

    monkeypatch.setattr(routes, "initialize_database", fake_initialize_database)
    return calls


def test_secret_key_override_reaches_app():
    app = create_app({"TESTING": True, "SECRET_KEY": "overridden-secret"})
    assert app.secret_key == "overridden-secret"


def test_max_content_length_override_reaches_app():
    app = create_app({"TESTING": True, "MAX_CONTENT_LENGTH": 4096})
    assert app.config["MAX_CONTENT_LENGTH"] == 4096


def test_session_lifetime_follows_timeout_override():
    app = create_app({"TESTING": True, "SESSION_TIMEOUT_SECONDS": 60})
    assert app.config["SESSION_TIMEOUT_SECONDS"] == 60
    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(seconds=60)


def test_database_path_override_is_used(captured_database_paths):
    create_app({"TESTING": True, "DATABASE_PATH": "data/override_target.db"})
    assert captured_database_paths == ["data/override_target.db"]


def test_defaults_apply_without_overrides(captured_database_paths):
    app = create_app({"TESTING": True})
    assert captured_database_paths == [config.DATABASE_PATH]
    assert app.secret_key == config.FLASK_SECRET_KEY
    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(
        seconds=app.config["SESSION_TIMEOUT_SECONDS"]
    )
