import io
import sqlite3
import tempfile
from pathlib import Path

import pytest
from docx import Document

from app import app
from config import Config
from utils.database import save_analysis
from utils.resume_builder import (
    ResumeBuilderError,
    extract_builder_prefill_from_analysis,
    generate_single_column_docx,
)


@pytest.fixture
def db_with_analyzed_resume(monkeypatch):
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_builder.db"
        monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))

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

        sample_resume = """
Aditya Mahajan
mahajan2005aditya@gmail.com | +91 9876543210 | Pune, Maharashtra | linkedin.com/in/aditya-mahajan | github.com/Aditya8369

Summary
Final-year B.E. Computer Engineering student focused on full-stack web apps and applied AI.

Education
Padmabhooshan Vasantdada Patil Institute of Technology (PVPIT), Pune — B.E. Computer Engineering (2022 - 2026)

Skills
Python, C++, Java, FastAPI, Flask, React, SQL, Docker

Experience
BharatCares — Data Analyst & Machine Learning Intern
- Automated analytics workflows in Python and SQL.

Projects
ScamTrap-AI
- Built a real-time counter-fraud conversational voice agent.

Certifications
- Gen AI Academy 2.0 by Google & Hack2Skill
"""
        save_analysis(
            analysis_id="ana-prefill-01",
            company_name="Google",
            target_role="Software Development Engineer",
            resume_text=sample_resume,
            job_description="SDE-1",
            result_payload={"ats_score": 88},
        )
        yield "ana-prefill-01"


def test_prefill_extracts_all_sections_from_analyzed_resume():
    prefill = extract_builder_prefill_from_analysis(
        {
            "id": "ana-123",
            "resume_text": (
                "Riya Kulkarni\nriya@example.com | +91 9123456789 | Pune\n"
                "Summary\nBackend engineer.\n"
                "Education\nB.Tech CS, COEP\n"
                "Skills\nPython, Go, PostgreSQL\n"
                "Projects\nDistributed Rate Limiter\n"
                "Experience\nIntern at Acme Corp\n"
                "Certifications\nAWS Cloud Practitioner\n"
            ),
        }
    )
    assert prefill["contact"]["full_name"] == "Riya Kulkarni"
    assert prefill["contact"]["email"] == "riya@example.com"
    assert "Backend engineer." in prefill["summary"]
    assert "COEP" in prefill["education"]
    assert "PostgreSQL" in prefill["skills"]
    assert "Distributed Rate Limiter" in prefill["projects"]
    assert "Acme Corp" in prefill["experience"]
    assert "AWS Cloud Practitioner" in prefill["certifications"]


def test_generate_single_column_docx_has_zero_tables_and_all_sections():
    docx_bytes = generate_single_column_docx(
        {
            "contact": {
                "full_name": "Aditya Mahajan",
                "email": "mahajan2005aditya@gmail.com",
                "phone": "+91 9876543210",
                "location": "Pune, India",
                "linkedin": "linkedin.com/in/aditya",
                "github": "github.com/Aditya8369",
            },
            "summary": "Final-year Computer Engineering student building scalable web and AI systems.",
            "education": "B.E. Computer Engineering, PVPIT Pune (SPPU)",
            "skills": "Python, FastAPI, Flask, React, Docker, SQL",
            "experience": "Data Analyst & ML Intern at BharatCares\n- Built automated ETL pipelines.",
            "projects": "CampusQuest\n- Full-stack placement tracker.",
            "certifications": "Gen AI Academy 2.0",
        }
    )

    assert docx_bytes.startswith(b"PK\x03\x04")
    doc = Document(io.BytesIO(docx_bytes))

    # Strict ATS requirement: single-column flow with ZERO layout tables
    assert len(doc.tables) == 0

    full_text = "\n".join(p.text for p in doc.paragraphs)
    for expected in (
        "Aditya Mahajan",
        "SUMMARY",
        "EDUCATION",
        "SKILLS",
        "EXPERIENCE",
        "PROJECTS",
        "CERTIFICATIONS",
        "BharatCares",
        "CampusQuest",
    ):
        assert expected in full_text


def test_export_requires_name_and_at_least_one_section():
    with pytest.raises(ResumeBuilderError, match="Full name is required"):
        generate_single_column_docx({"contact": {"full_name": ""}, "skills": "Python"})

    with pytest.raises(ResumeBuilderError, match="at least one resume section"):
        generate_single_column_docx({"contact": {"full_name": "Aditya Mahajan"}})


def test_resume_builder_routes_prefill_and_docx_download(db_with_analyzed_resume):
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    page_resp = client.get(f"/resume-builder?analysis_id={db_with_analyzed_resume}")
    assert page_resp.status_code == 200
    html = page_resp.get_data(as_text=True)
    assert "Aditya Mahajan" in html
    assert "BharatCares" in html
    assert "ScamTrap-AI" in html

    export_resp = client.post(
        "/api/resume-builder/export-docx",
        json={
            "contact": {"full_name": "Aditya Mahajan", "email": "mahajan2005aditya@gmail.com"},
            "summary": "Software developer",
            "skills": "Python, Flask, React",
        },
    )
    assert export_resp.status_code == 200
    assert (
        export_resp.headers["Content-Type"]
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert export_resp.data.startswith(b"PK\x03\x04")
