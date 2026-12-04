"""The `/analyze` view must not shadow its own error handling (#945).

A duplicated `except` clause is valid syntax, so flake8's `E9,F63,F7,F82` gate in
`ci.yml` cannot see it. This asserts the shape directly: every consecutive handler
pair inside `routes/analysis.py` has to catch different types, otherwise the later
one is unreachable code.
"""

import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def duplicate_handler_pairs(relative_path: str):
    tree = ast.parse((ROOT / relative_path).read_text(encoding="utf-8"))
    pairs = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        dumped = [ast.dump(handler.type) for handler in node.handlers if handler.type is not None]
        for index in range(len(dumped) - 1):
            if dumped[index] == dumped[index + 1]:
                pairs.append((node.handlers[index].lineno, node.handlers[index + 1].lineno))
    return pairs


def test_analysis_routes_have_no_unreachable_handlers():
    assert duplicate_handler_pairs("routes/analysis.py") == []


# --- behaviour ------------------------------------------------------------
# The dead handler also carried the whole user-facing error path: JSON for async/XHR
# callers and a flashed redirect for plain form posts. With the first handler winning,
# `analyze()` returned None and Flask raised instead.

BOOM = "coordinator exploded"


@pytest.fixture
def isolated_app(tmp_path, monkeypatch):
    import config

    monkeypatch.setattr(config, "DATABASE_PATH", str(tmp_path / "err_handlers.db"))
    monkeypatch.setattr(config, "BASE_DIR", str(tmp_path))

    from utils.database import init_db

    init_db()

    from app import app

    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    return app


@pytest.fixture
def exploding_workflow(monkeypatch, isolated_app):
    import routes.analysis as analysis_routes

    def _boom(*args, **kwargs):
        raise RuntimeError(BOOM)

    monkeypatch.setattr(analysis_routes, "_extract_and_validate_resume", _boom)
    return isolated_app.test_client()


def test_xhr_caller_gets_json_500(exploding_workflow):
    resp = exploding_workflow.post(
        "/analyze",
        headers={"X-Requested-With": "XMLHttpRequest"},
        data={"company": "Google", "job_description": "SDE"},
    )

    assert resp.status_code == 500
    body = resp.get_json()
    assert body["success"] is False
    assert isinstance(body["error"], str) and body["error"]


def test_form_post_gets_flashed_redirect(exploding_workflow):
    resp = exploding_workflow.post(
        "/analyze",
        data={"company": "Google", "job_description": "SDE"},
        follow_redirects=True,
    )

    assert resp.status_code == 200
    assert BOOM not in resp.get_data(as_text=True)


def test_async_caller_gets_json_500(exploding_workflow):
    resp = exploding_workflow.post(
        "/analyze?async=true",
        data={"company": "Google", "job_description": "SDE"},
    )

    assert resp.status_code == 500
    assert resp.get_json()["success"] is False
