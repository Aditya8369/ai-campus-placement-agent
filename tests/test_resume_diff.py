import tempfile
from pathlib import Path

import pytest
from flask import Flask

from blueprints.resume_diff import resume_diff_bp
from config import Config
from utils.resume_diff_engine import (
    ResumeDiffError,
    compare_resume_versions,
    delete_resume_version,
    list_resume_versions,
    save_resume_version,
)


@pytest.fixture
def isolated_diff_db(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_resume_diff.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
        yield str(db_path)


@pytest.fixture
def standalone_diff_app(isolated_diff_db):
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.secret_key = "test-diff-secret"
    test_app.register_blueprint(resume_diff_bp)
    return test_app


def test_compare_resume_versions_computes_line_diff_keywords_words_and_score_delta(isolated_diff_db):
    user_id = "user-diff-1"

    v1 = save_resume_version(
        user_id=user_id,
        payload={
            "version_label": "v1 - Initial Draft",
            "target_company": "Google",
            "target_role": "SDE-1",
            "ats_score": 68.0,
            "resume_text": (
                "Summary\nComputer Science student.\n"
                "Skills\nPython, SQL\n"
                "Projects\nWorked on a web application for student records."
            ),
        },
        db_path=isolated_diff_db,
    )

    v2 = save_resume_version(
        user_id=user_id,
        payload={
            "version_label": "v2 - Quantified & Containerized",
            "target_company": "Google",
            "target_role": "SDE-1",
            "ats_score": 86.5,
            "resume_text": (
                "Summary\nFinal-year Computer Science student focused on distributed backend systems.\n"
                "Skills\nPython, SQL, FastAPI, Docker, PostgreSQL, Redis\n"
                "Projects\nEngineered a containerized student portal reducing API latency by 42%."
            ),
        },
        db_path=isolated_diff_db,
    )

    comp = compare_resume_versions(
        user_id=user_id,
        base_version_id=v1["id"],
        target_version_id=v2["id"],
        db_path=isolated_diff_db,
    )

    metrics = comp["metrics"]
    assert metrics["score_delta"] == 18.5
    assert metrics["score_delta_formatted"] == "+18.5"
    assert metrics["word_count_delta"] > 0
    assert metrics["added_lines"] >= 1
    assert metrics["removed_lines"] >= 1
    assert {"docker", "fastapi", "postgresql", "redis"}.issubset(set(metrics["gained_keywords"]))
    assert any(r["type"] in ("modified", "added", "removed") for r in comp["split_diff_rows"])

    assert delete_resume_version(user_id=user_id, version_id=v1["id"], db_path=isolated_diff_db) is True
    assert len(list_resume_versions(user_id=user_id, db_path=isolated_diff_db)) == 1


def test_validation_guards_reject_short_resume_or_missing_label(isolated_diff_db):
    with pytest.raises(ResumeDiffError, match="Version label is required"):
        save_resume_version(
            user_id="user-val",
            payload={"version_label": "", "resume_text": "Valid resume text with enough length to pass check."},
            db_path=isolated_diff_db,
        )

    with pytest.raises(ResumeDiffError, match="at least 30 characters"):
        save_resume_version(
            user_id="user-val",
            payload={"version_label": "v1", "resume_text": "Too short"},
            db_path=isolated_diff_db,
        )


def test_resume_diff_blueprint_routes(standalone_diff_app):
    client = standalone_diff_app.test_client()

    page = client.get("/resume-diff")
    assert page.status_code == 200
    assert "Resume Version Diff & Score Progression Tracker" in page.get_data(as_text=True)

    r1 = client.post(
        "/api/resume-versions",
        json={
            "version_label": "Draft 1",
            "ats_score": 70.0,
            "resume_text": "Skills\nPython, Git\nExperience\nBuilt Flask backend routes for internal portal.",
        },
    )
    assert r1.status_code == 201
    v1_id = r1.get_json()["version"]["id"]

    r2 = client.post(
        "/api/resume-versions",
        json={
            "version_label": "Draft 2",
            "ats_score": 84.0,
            "resume_text": "Skills\nPython, Git, Docker, Kubernetes, AWS\nExperience\nScaled Flask microservices handling 5000 req/s.",
        },
    )
    assert r2.status_code == 201
    v2_id = r2.get_json()["version"]["id"]

    comp_resp = client.post(
        "/api/resume-versions/compare",
        json={"base_version_id": v1_id, "target_version_id": v2_id},
    )
    assert comp_resp.status_code == 200
    comp_data = comp_resp.get_json()["comparison"]
    assert comp_data["metrics"]["score_delta"] == 14.0
    assert "kubernetes" in comp_data["metrics"]["gained_keywords"]
    assert comp_data["metrics"]["higher_scoring_version_id"] == v2_id
    assert len(comp_data["section_comparison"]) == 5

    # Owner rename succeeds
    rename_resp = client.patch(
        f"/api/resume-versions/{v1_id}",
        json={"version_label": "Draft 1 Renamed"},
    )
    assert rename_resp.status_code == 200
    assert rename_resp.get_json()["version"]["version_label"] == "Draft 1 Renamed"

    # Non-owner rename/delete fails with 403
    with client.session_transaction() as sess:
        sess["user_id"] = "intruder-user"
    assert client.patch(f"/api/resume-versions/{v1_id}", json={"version_label": "Hacked"}).status_code == 403
    assert client.delete(f"/api/resume-versions/{v1_id}").status_code == 403
