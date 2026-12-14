import pytest
from flask import Flask

from blueprints.portfolio_audit import portfolio_audit_bp
from utils.portfolio_audit_engine import (
    PortfolioAuditError,
    check_bullet_conciseness,
    check_date_consistency,
    check_link_syntax_validity,
    check_tech_stack_coverage,
    run_portfolio_readiness_audit,
)


@pytest.fixture
def standalone_audit_app():
    test_app = Flask(__name__, template_folder="../templates")
    test_app.config["TESTING"] = True
    test_app.register_blueprint(portfolio_audit_bp)
    return test_app


def test_clean_resume_and_projects_pass_all_four_checks():
    clean_resume = """
Aditya Mahajan
https://github.com/Aditya8369 | https://www.linkedin.com/in/aditya-mahajan

Experience
BharatCares — Data Analyst & ML Intern (Jun 2026 – Sep 2026)
- Automated Python and SQL data pipelines reducing report generation latency by 40%.
- Built interactive Streamlit dashboards tracking 15+ key operational metrics.

Education
PVPIT Pune — B.E. Computer Engineering (Aug 2022 – May 2026)
"""
    clean_projects = """
ScamTrap-AI (https://github.com/Aditya8369/ScamTrap-AI)
Tech Stack: Python, FastAPI, AssemblyAI, Docker
- Engineered a real-time counter-fraud voice agent achieving sub-400ms turn latency.
"""

    report = run_portfolio_readiness_audit(
        resume_text=clean_resume,
        project_descriptions=clean_projects,
    )
    assert report["score"] == 100
    assert report["passed_count"] == 4
    assert all(c["passed"] for c in report["checks"])


def test_detects_broken_links_mixed_dates_missing_tech_and_long_bullets():
    # 1. Broken / localhost URLs
    link_res = check_link_syntax_validity("Check my app at http://localhost:3000 and htp://broken-site")
    assert link_res["passed"] is False
    assert any("Local development URL" in i for i in link_res["issues"])
    assert any("Malformed URL syntax" in i for i in link_res["issues"])

    # 2. Mixed date styles (Month_YYYY vs MM_YYYY)
    date_res = check_date_consistency("Internship: Jun 2026 - Sep 2026 | Graduation: 05/2026")
    assert date_res["passed"] is False
    assert any("Inconsistent date formats" in i for i in date_res["issues"])

    # 3. Missing tech stack in project description
    tech_res = check_tech_stack_coverage(
        resume_text="Skills: Python",
        project_descriptions="Campus Portal\n- Built a website for students to register for drives.",
    )
    assert tech_res["passed"] is False
    assert any("does not explicitly mention its tech stack" in i for i in tech_res["issues"])

    # 4. Verbose bullet (> 28 words) and tiny bullet (< 5 words)
    verbose_bullet = "- " + " ".join(["word"] * 34)
    tiny_bullet = "- Fixed bugs"
    bullet_res = check_bullet_conciseness(f"{verbose_bullet}\n{tiny_bullet}")
    assert bullet_res["passed"] is False
    assert any("exceed 28 words" in i for i in bullet_res["issues"])
    assert any("under 5 words" in i for i in bullet_res["issues"])


def test_empty_inputs_raise_validation_error():
    with pytest.raises(PortfolioAuditError, match="paste your resume text"):
        run_portfolio_readiness_audit(resume_text="   ", project_descriptions="")


def test_portfolio_audit_blueprint_routes(standalone_audit_app):
    client = standalone_audit_app.test_client()

    page = client.get("/portfolio-audit")
    assert page.status_code == 200
    assert "Peer Resume & Project Portfolio Readiness Checklist" in page.get_data(as_text=True)

    resp = client.post(
        "/api/portfolio/audit",
        json={
            "resume_text": "https://github.com/student\nJun 2026\n- Built Flask API in Python and SQL.",
            "project_descriptions": "Project One\nTech Stack: React, Node.js\n- Deployed responsive portal.",
        },
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["score"] == 100
