import json
from unittest.mock import patch

import pytest

from app import app
from utils.resume_section_parser import (
    MAX_PASTED_RESUME_CHARS,
    ResumeParseValidationError,
    assemble_resume_from_sections,
    detect_linkedin_pdf_layout,
    parse_resume_sections,
    validate_pasted_resume_text,
)

LINKEDIN_EXPORT_SAMPLE = """
Contact
www.linkedin.com/in/aditya-mahajan-dev
Top Skills
Python (Programming Language)
Distributed Systems
Docker

Aditya Mahajan
Final-Year Computer Engineering Student at PVPIT Pune
Summary
Software engineering student focused on backend APIs, open-source tools, and applied AI.
Experience
BharatCares
Data Analyst & Machine Learning Intern
June 2026 - September 2026
Built automated ETL pipelines and predictive analytics dashboards in Python.
Page 1 of 2
Education
Padmabhooshan Vasantdada Patil Institute of Technology (PVPIT)
Bachelor of Engineering - BE, Computer Engineering (2022 - 2026)
Page 2 of 2
"""


def test_pasted_text_enforces_min_and_max_length():
    with pytest.raises(ResumeParseValidationError, match="too short"):
        validate_pasted_resume_text("Short text", min_chars=50, max_chars=500)

    oversized = "A" * (MAX_PASTED_RESUME_CHARS + 1)
    with pytest.raises(ResumeParseValidationError, match="exceeds the maximum allowed length"):
        validate_pasted_resume_text(oversized)

    valid = validate_pasted_resume_text("B" * 200, min_chars=50, max_chars=500)
    assert len(valid) == 200


def test_linkedin_save_to_pdf_layout_recognition_and_section_extraction():
    assert detect_linkedin_pdf_layout(LINKEDIN_EXPORT_SAMPLE) is True

    parsed = parse_resume_sections(LINKEDIN_EXPORT_SAMPLE)
    assert parsed["is_linkedin_pdf"] is True
    assert parsed["source_format"] == "linkedin_pdf"
    assert "experience" in parsed["detected_sections"]
    assert "education" in parsed["detected_sections"]
    assert "skills" in parsed["detected_sections"]

    sections = parsed["sections"]
    assert "Python (Programming Language)" in sections["skills"]
    assert "BharatCares" in sections["experience"]
    assert "PVPIT" in sections["education"]
    # LinkedIn page footers must be stripped
    assert "Page 1 of 2" not in sections["experience"]
    assert "Page 2 of 2" not in sections["education"]


def test_preview_endpoint_and_corrected_sections_submission():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    client = app.test_client()

    # 1. Preview LinkedIn-formatted pasted text
    preview_resp = client.post(
        "/api/resume/preview",
        data={"pasted_resume_text": LINKEDIN_EXPORT_SAMPLE},
    )
    assert preview_resp.status_code == 200
    preview_data = preview_resp.get_json()
    assert preview_data["success"] is True
    assert preview_data["is_linkedin_pdf"] is True
    assert "BharatCares" in preview_data["sections"]["experience"]

    # 2. Student corrects a section in the preview and submits /analyze
    corrected = dict(preview_data["sections"])
    corrected["skills"] = "Python, FastAPI, Docker, PostgreSQL, Kubernetes"

    assembled = assemble_resume_from_sections(corrected)
    assert "Kubernetes" in assembled
    assert "EXPERIENCE\nBharatCares" in assembled

    with patch(
        "agents.coordinator.generate_structured_json",
        return_value={"ats_score": 89},
    ) as mock_ai:
        analyze_resp = client.post(
            "/analyze",
            data={
                "pasted_resume_text": LINKEDIN_EXPORT_SAMPLE,
                "corrected_sections_json": json.dumps(corrected),
                "company_name": "Google",
                "target_role": "SDE-1",
            },
        )
        assert analyze_resp.status_code in (200, 302)
        called_prompt = mock_ai.call_args.kwargs["prompt"]
        assert "Kubernetes" in called_prompt
