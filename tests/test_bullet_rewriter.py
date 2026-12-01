from unittest.mock import patch

import pytest
from flask import Flask

from blueprints.bullet_rewriter import bullet_rewriter_bp
from utils.bullet_rewriter_engine import (
    BulletRewriterError,
    _contains_invented_numbers,
    analyze_bullet_weaknesses,
    rewrite_resume_bullets,
)


@pytest.fixture
def standalone_rewriter_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(bullet_rewriter_bp)
    return test_app


def test_flags_weak_phrasing_and_inserts_bracketed_metric_prompts():
    diag = analyze_bullet_weaknesses("Worked on backend APIs for student portal")
    assert diag["is_weak"] is True
    assert diag["has_existing_metric"] is False
    phrases = [f["phrase"] for f in diag["flags"]]
    assert "Worked on" in phrases
    assert "Missing quantified impact" in phrases

    result = rewrite_resume_bullets(
        raw_bullets="Worked on backend APIs for student portal",
        domain="backend_systems",
        use_ai=False,
    )
    entry = result["results"][0]
    assert entry["rewritten"].startswith("Architected ")
    assert "[" in entry["rewritten"] and "]" in entry["rewritten"]
    assert "Worked on" not in entry["rewritten"]


def test_preserves_existing_metrics_without_adding_duplicate_placeholder():
    result = rewrite_resume_bullets(
        raw_bullets="Helped with optimizing SQL queries reducing latency by 42%",
        domain="backend_systems",
        use_ai=False,
    )
    entry = result["results"][0]
    assert entry["diagnostics"]["has_existing_metric"] is True
    assert "42%" in entry["rewritten"]
    assert entry["inserted_metric_prompt"] == ""


def test_anti_hallucination_guard_rejects_ai_invented_numbers(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    assert _contains_invented_numbers("Built a web scraper in Python", "Built a web scraper processing 50,000 pages/day") is True
    assert _contains_invented_numbers("Built a web scraper in Python", "Engineered a web scraper in Python, processing [N+ pages/day].") is False

    hallucinated_ai = {
        "rewrites": [
            {
                "original": "Worked on ML model for spam detection",
                "rewritten": "Trained ML model for spam detection achieving 98.7% accuracy across 200,000 emails.",
            }
        ]
    }
    with patch("utils.bullet_rewriter_engine.generate_structured_json", return_value=hallucinated_ai):
        output = rewrite_resume_bullets(
            raw_bullets="Worked on ML model for spam detection",
            domain="ai_ml",
            use_ai=True,
        )

    rewritten = output["results"][0]["rewritten"]
    assert "98.7%" not in rewritten
    assert "200,000" not in rewritten
    assert "[" in rewritten and "]" in rewritten


def test_validation_rejects_empty_or_oversized_batches():
    with pytest.raises(BulletRewriterError, match="at least one resume bullet"):
        rewrite_resume_bullets(raw_bullets="   \n  ")

    too_many = "\n".join(f"Built feature {i}" for i in range(15))
    with pytest.raises(BulletRewriterError, match="at most 12 bullet points"):
        rewrite_resume_bullets(raw_bullets=too_many)


def test_bullet_rewriter_blueprint_routes(standalone_rewriter_app):
    client = standalone_rewriter_app.test_client()

    page = client.get("/bullet-rewriter")
    assert page.status_code == 200
    assert "Resume Action-Verb & Quantified Bullet Rewriter" in page.get_data(as_text=True)

    api_resp = client.post(
        "/api/bullets/rewrite",
        json={
            "domain": "frontend_ui",
            "bullets": "Helped with building responsive dashboard components\nWas responsible for fixing CSS bugs",
        },
    )
    assert api_resp.status_code == 200
    data = api_resp.get_json()
    assert data["success"] is True
    assert data["total_bullets"] == 2
    assert data["weak_bullets_flagged"] == 2