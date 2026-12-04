"""
Unit and Integration Tests for Production Debug Mode & WSGI Server Security (#DisableDebug).
=============================================================================================
Verifies:
1. `get_startup_debug_mode()` strictly enforces fail-closed debug=False in production.
2. In non-production, debug mode is off by default and enabled only with explicit intent.
3. Production WSGI entrypoint (`wsgi.py`) exposes Flask app with debug=False.
4. Gunicorn configuration (`gunicorn.conf.py`) configures production workers and sets FLASK_DEBUG=0.
5. Container and platform definitions (`Dockerfile`, `Procfile`, `docker-compose.yml`) use production WSGI server.
"""

import os
import sys
from pathlib import Path
import pytest
from app import get_startup_debug_mode


def test_startup_debug_mode_production_env(monkeypatch):
    """Debug mode must be strictly disabled in production even if FLASK_DEBUG is 1 or --debug passed."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setattr(sys, "argv", ["app.py", "--debug"])
    assert get_startup_debug_mode() is False


def test_startup_debug_mode_flask_env_production(monkeypatch):
    """FLASK_ENV=production must force debug mode off."""
    monkeypatch.setenv("APP_ENV", "")
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("FLASK_DEBUG", "true")
    monkeypatch.setattr(sys, "argv", ["app.py", "--debug"])
    assert get_startup_debug_mode() is False


def test_startup_debug_mode_vercel_serverless(monkeypatch):
    """VERCEL=1 must force debug mode off even if --debug argument is supplied."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(sys, "argv", ["app.py", "--debug"])
    assert get_startup_debug_mode() is False


def test_startup_debug_mode_development_defaults(monkeypatch):
    """Safe development default is False when no debug flag or env var is present."""
    monkeypatch.setenv("APP_ENV", "")
    monkeypatch.setenv("FLASK_ENV", "")
    monkeypatch.setenv("FLASK_DEBUG", "")
    monkeypatch.setenv("VERCEL", "")
    monkeypatch.setattr(sys, "argv", ["app.py"])
    assert get_startup_debug_mode() is False


def test_startup_debug_mode_cli_debug_flag(monkeypatch):
    """In non-production, passing --debug CLI flag activates debug mode."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FLASK_ENV", "")
    monkeypatch.setenv("FLASK_DEBUG", "")
    monkeypatch.setenv("VERCEL", "")
    monkeypatch.setattr(sys, "argv", ["app.py", "--debug"])
    assert get_startup_debug_mode() is True


def test_startup_debug_mode_env_flask_debug(monkeypatch):
    """In non-production, setting FLASK_DEBUG=1 activates debug mode."""
    monkeypatch.setenv("APP_ENV", "")
    monkeypatch.setenv("FLASK_ENV", "")
    monkeypatch.setenv("FLASK_DEBUG", "1")
    monkeypatch.setenv("VERCEL", "")
    monkeypatch.setattr(sys, "argv", ["app.py"])
    assert get_startup_debug_mode() is True


def test_startup_debug_mode_app_env_development(monkeypatch):
    """In non-production, setting APP_ENV=development activates debug mode."""
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("FLASK_ENV", "")
    monkeypatch.setenv("FLASK_DEBUG", "")
    monkeypatch.setenv("VERCEL", "")
    monkeypatch.setattr(sys, "argv", ["app.py"])
    assert get_startup_debug_mode() is True


def test_wsgi_entrypoint_debug_disabled():
    """`wsgi.py` must export `app` with debug explicitly disabled."""
    import wsgi
    assert hasattr(wsgi, "app")
    assert wsgi.app.debug is False
    assert wsgi.app.config.get("DEBUG") is False


def test_gunicorn_conf_settings():
    """`gunicorn.conf.py` must define binding, workers, and on_starting hook."""
    import gunicorn.conf as gconf
    conf_path = Path(__file__).resolve().parent.parent / "gunicorn.conf.py"
    assert conf_path.exists()

    gconf_vars = {}
    with open(conf_path, "r", encoding="utf-8") as f:
        code = f.read()
    exec(compile(code, str(conf_path), "exec"), gconf_vars)

    assert "bind" in gconf_vars
    assert "workers" in gconf_vars
    assert gconf_vars["workers"] >= 2
    assert "timeout" in gconf_vars
    assert "on_starting" in gconf_vars

    class DummyServer:
        class DummyLog:
            def info(self, msg):
                pass
        log = DummyLog()

    # Verify lifecycle hook enforces FLASK_DEBUG=0
    gconf_vars["on_starting"](DummyServer())
    assert os.environ.get("FLASK_DEBUG") == "0"
    assert os.environ.get("APP_ENV") == "production"


def test_dockerfile_production_wsgi():
    """`Dockerfile` must invoke Gunicorn WSGI server and set production environment."""
    dockerfile_path = Path(__file__).resolve().parent.parent / "Dockerfile"
    assert dockerfile_path.exists()
    content = dockerfile_path.read_text(encoding="utf-8")

    assert "FLASK_DEBUG=0" in content
    assert "APP_ENV=production" in content
    assert "CMD [\"gunicorn\"" in content
    assert "wsgi:app" in content
    assert "python app.py" not in content


def test_procfile_production_wsgi():
    """`Procfile` must run gunicorn with gunicorn.conf.py and wsgi:app."""
    procfile_path = Path(__file__).resolve().parent.parent / "Procfile"
    assert procfile_path.exists()
    content = procfile_path.read_text(encoding="utf-8")
    assert "web: gunicorn" in content
    assert "--config gunicorn.conf.py" in content
    assert "wsgi:app" in content


def test_docker_compose_production_environment():
    """`docker-compose.yml` must set APP_ENV=production and FLASK_DEBUG=0."""
    dc_path = Path(__file__).resolve().parent.parent / "docker-compose.yml"
    assert dc_path.exists()
    content = dc_path.read_text(encoding="utf-8")
    assert "APP_ENV=production" in content
    assert "FLASK_DEBUG=0" in content
