import pytest
from flask import Flask

from blueprints.bullet_rewriter import bullet_rewriter_bp
from utils.bullet_rewriter_engine import (
    BulletRewriterError,
    analyze_resume_bullets_batch,
    analyze_single_resume_bullet,
    render_rewritten_bullets_markdown,
)


@pytest.fixture
def standalone_rewriter_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(bullet_rewriter_bp)
    return test_app


def test_detects_weak_verb_and_prompts_for_missing_latency_scale_accuracy():
    weak_res = analyze_single_resume_bullet(
        "Worked on a REST API in Python and FastAPI for student placement records."
    )

    assert weak_res["has_strong_opener"] is False
    assert weak_res["detected_weak_phrase"] == "worked on"
    assert "Engineered" in weak_res["suggested_verbs"]
    assert weak_res["metrics_detected"]["any"] is False
    assert len(weak_res["missing_metric_prompts"]) == 3
    assert len(weak_res["xyz_rewrites"]) >= 3
    assert "FastAPI" in weak_res["xyz_rewrites"][0]["rewritten_bullet"]


def test_scores_strong_quantified_bullet_higher_than_unquantified_draft():
    batch = analyze_resume_bullets_batch(
        raw_bullets_text=(
            "- Helped with database queries for user search.\n"
            "- Optimized PostgreSQL and Redis search queries in Python, cutting p95 latency by 62% (to 75ms) across 2,500 req/sec."
        ),
        domain_focus="performance_scale",
    )

    assert batch["bullet_count"] == 2
    assert batch["weak_verb_count"] == 1
    assert batch["unquantified_count"] == 1
    weak_item, strong_item = batch["bullets"]
    assert strong_item["impact_score"] > weak_item["impact_score"]
    assert strong_item["metrics_detected"]["latency"] is True
    assert strong_item["metrics_detected"]["scale"] is True
    assert strong_item["metrics_detected"]["accuracy_or_pct"] is True

    md = render_rewritten_bullets_markdown(batch)
    assert "# Polished Resume Bullets (XYZ Impact Formula)" in md
    assert "**XYZ-Formula Rewrite Templates:**" in md


def test_validation_rejects_empty_bullet_text():
    with pytest.raises(BulletRewriterError, match="paste at least one resume bullet"):
        analyze_resume_bullets_batch("   ")


def test_bullet_rewriter_blueprint_routes(standalone_rewriter_app):
    client = standalone_rewriter_app.test_client()

    page = client.get("/bullet-rewriter")
    assert page.status_code == 200
    assert "Resume Bullet Action-Verb & Quantified-Impact Rewriter" in page.get_data(as_text=True)

    payload = {
        "bullets_text": "Responsible for building Docker deployment pipelines.",
        "domain_focus": "reliability_devops",
    }
    analyze_resp = client.post("/api/bullet-rewriter/analyze", json=payload)
    assert analyze_resp.status_code == 200
    body = analyze_resp.get_json()
    assert body["success"] is True
    assert body["weak_verb_count"] == 1

    export_resp = client.post("/api/bullet-rewriter/export.md", json=payload)
    assert export_resp.status_code == 200
    assert "text/markdown" in export_resp.headers["Content-Type"]
    assert b"# Polished Resume Bullets" in export_resp.data
