"""
Unit & Integration Tests for Versioned Prompt Templates and Loader (#984).

Verifies:
1. Every template file in `prompts/` loads with a valid version header and metadata.
2. Rendering every single template with sample inputs succeeds and preserves key instructions.
3. Missing or None placeholders fail fast with clear `MissingPromptPlaceholderError`.
4. Malformed template files (missing `# Version:` or mismatched placeholders) fail fast at load time.
5. Backward-compatible `prompts.*` attributes remain functional with zero inline prompt text.
6. AI agent/service outputs record `prompt_version` and `prompt_template`.
"""

from pathlib import Path
from unittest.mock import patch

import pytest

import prompts
from utils.prompt_loader import (
    MissingPromptPlaceholderError,
    PromptTemplateError,
    get_prompt_version,
    list_prompts,
    load_all_prompts,
    load_prompt,
    parse_prompt_file,
    render_prompt,
)

SAMPLE_VALUES = {
    "company_name": "Acme Corp",
    "company_details": "Product engineering team focused on distributed APIs.",
    "job_description": "Seeking Backend Engineer skilled in Python, Flask, and SQL.",
    "resume_text": "Jane Doe - Python Engineer. Built Flask APIs and SQL services.",
    "original_prompt": "Previous prompt context here.",
    "question_type": "Technical",
    "question": "How does SQLite WAL mode work?",
    "candidate_answer": "WAL appends writes to a write-ahead log so readers do not block writers.",
    "difficulty": "Medium",
    "category": "Graphs",
    "problem_title": "Course Schedule",
    "problem_description": "Determine whether all courses can be completed.",
    "constraints": "1 <= N <= 2000",
    "test_cases": "[{\"input\": \"2, [[1,0]]\", \"expected_output\": \"true\"}]",
    "language": "python",
    "candidate_code": "def solve():\n    return True",
    "answer": "During my internship I noticed slow queries, refactored indexes, and cut latency.",
    "speech_metrics_str": "{\"words_per_minute\": 135}",
    "role_title": "Software Engineer",
    "tone": "formal",
    "matched_skills": "Python, SQL",
    "strengths": "Backend APIs, Testing",
    "resume_summary": "Backend engineer experienced with Python and SQL services.",
    "ats_score": 82,
    "experience_context": "Built campus placement tracking REST API in Flask.",
    "candidate_name": "Jane Doe",
    "skills": "Python, Flask, SQL",
    "resume_context": "CS Senior with Flask internship.",
    "practice_text": "Hi, I am a final-year CS student building backend APIs in Python and Flask.",
    "word_count": 14,
    "estimated_speaking_seconds": 6,
    "topic_title": "AI in Education",
    "topic_description": "Debate opportunities and limits of AI tutors.",
    "contribution_type": "opening",
    "contribution_text": "Artificial intelligence can personalize practice while requiring academic integrity.",
    "target_role": "Backend Engineer",
    "bullets_json": "[\"Built web API in Python\"]",
    "original_bullet": "Built web API in Python and SQL",
    "role_target": "Backend Engineer",
    "context": "University capstone project",
    "note_type": "thank_you",
    "note_type_label": "Thank-You Note",
    "interview_detail": "discussing API latency bottlenecks",
    "detail_instruction": "Reference discussing API latency bottlenecks.",
    "headline": "CS Student | Python Developer",
    "about": "Final-year computer science student passionate about backend services.",
    "experience": "Built REST APIs with Flask and SQLite.",
    "candidate_submission_json": "{\"question\": \"Tell me a weakness\", \"student_answer\": \"I over-test.\"}",
    "project_title": "Campus API Gateway",
    "tech_stack": "Python, Flask, SQLite",
    "project_description": "Implemented an authenticated API gateway with rate limiting.",
}


def test_all_prompt_files_load_and_render_with_key_instructions():
    """Every template in prompts/ loads cleanly, renders with sample data, and preserves instructions."""
    names = list_prompts()
    assert len(names) >= 15
    for core_task in ("analysis", "interview_eval", "cover_letter", "summary"):
        assert core_task in names

    loaded = load_all_prompts()
    assert set(loaded.keys()) == set(names)

    for name, tpl in loaded.items():
        assert tpl.version, f"{name} missing version"
        kwargs = {ph: SAMPLE_VALUES[ph] for ph in tpl.required_placeholders}
        rendered = tpl.render(**kwargs)

        assert rendered.name == name
        assert rendered.version == tpl.version
        assert rendered.user_prompt.strip() != ""
        combined = f"{rendered.system_instruction}\n{rendered.user_prompt}"

        # Sample values substituted
        for ph in tpl.required_placeholders:
            val_str = str(kwargs[ph])
            if "\n" not in val_str and len(val_str) < 80:
                assert val_str in combined, f"Value for '{ph}' missing in rendered '{name}'"

        # Declared key instructions must remain present after edits
        for key_inst in tpl.key_instructions:
            assert key_inst in combined, (
                f"Key instruction {key_inst!r} missing from prompt '{name}'"
            )


def test_missing_or_none_placeholder_fails_fast_with_clear_error():
    """Rendering any template without all required placeholders fails fast cleanly."""
    tpl = load_prompt("analysis")
    with pytest.raises(MissingPromptPlaceholderError) as exc_info:
        tpl.render(company_name="Acme Corp", company_details="Tech")

    err_msg = str(exc_info.value)
    assert "analysis" in err_msg
    assert "resume_text" in err_msg
    assert "job_description" in err_msg

    with pytest.raises(MissingPromptPlaceholderError) as none_exc:
        render_prompt(
            "cover_letter",
            resume_text=None,
            job_description="JD",
            company_name="Acme",
            role_title="SWE",
            tone="formal",
        )
    assert "resume_text" in str(none_exc.value)


def test_loader_rejects_missing_version_or_placeholder_drift(tmp_path: Path):
    """Template parser fails fast when `# Version:` is absent or placeholders mismatch."""
    no_ver = tmp_path / "bad_no_version.txt"
    no_ver.write_text("=== USER ===\nHello {name}\n", encoding="utf-8")
    with pytest.raises(PromptTemplateError) as exc1:
        parse_prompt_file(no_ver)
    assert "Version" in str(exc1.value)

    mismatch = tmp_path / "bad_mismatch.txt"
    mismatch.write_text(
        "# Prompt-Name: bad_mismatch\n"
        "# Version: 1.0.0\n"
        "# Required-Placeholders: name\n\n"
        "=== USER ===\nHello {name} for {company}\n",
        encoding="utf-8",
    )
    with pytest.raises(PromptTemplateError) as exc2:
        parse_prompt_file(mismatch)
    assert "placeholder mismatch" in str(exc2.value).lower()


def test_prompts_facade_backward_compatibility_and_no_inline_text():
    """prompts.py remains backward-compatible while storing zero inline prompt text."""
    assert "Strict Rules" in prompts.ANALYSIS_SYSTEM_INSTRUCTION
    assert "{resume_text}" in prompts.ANALYSIS_USER_PROMPT_TEMPLATE
    assert "{candidate_answer}" in prompts.INTERVIEW_EVAL_USER_PROMPT_TEMPLATE

    facade_src = (Path(__file__).resolve().parent.parent / "prompts.py").read_text(encoding="utf-8")
    assert "You are an expert" not in facade_src


def test_results_record_prompt_version_for_cover_letter_and_interview(monkeypatch):
    """Cover letter and interview scoring record the template prompt_version on AI results."""
    from agents.interview_agent import InterviewAgent
    from agents.outreach_agent import OutreachGeneratorAgent

    outreach = OutreachGeneratorAgent()
    mock_cl_payload = {
        "cover_letter": (
            "Dear Hiring Team,\n\n"
            + " ".join(["Python Flask SQL engineering impact."] * 14)
            + "\n\nSincerely,\nCandidate"
        ),
        "matched_skills": ["Python", "Flask", "SQL"],
    }
    with patch("agents.outreach_agent.generate_json_response", return_value=mock_cl_payload):
        cl_result = outreach.generate_tailored_cover_letter(
            resume_text="Built Python and Flask web APIs backed by SQL databases.",
            job_description="Looking for Python and Flask engineer.",
            company_name="Acme Corp",
            tone="formal",
        )
    assert cl_result is not None
    assert cl_result["prompt_version"] == get_prompt_version("cover_letter")
    assert cl_result["prompt_template"] == "cover_letter"

    interview_agent = InterviewAgent()
    mock_eval = {
        "confidence_score": 82,
        "communication_score": 84,
        "technical_accuracy": 86,
        "verbal_clarity_score": 85,
        "filler_words_detected": [],
        "filler_word_count": 0,
        "suggestions": ["Add latency numbers."],
        "feedback": "Good structured answer.",
    }
    with patch("agents.interview_agent.generate_json_response", return_value=mock_eval):
        eval_result = interview_agent.evaluate_answer(
            question="Explain database indexing.",
            answer="Indexes speed up reads using B-tree lookup structures at the cost of extra write overhead.",
            question_type="Technical",
        )
    assert eval_result["prompt_version"] == get_prompt_version("interview_eval")
    assert eval_result["prompt_template"] == "interview_eval"


def test_coordinator_and_section_retry_record_prompt_version():
    """Coordinator analysis and section retry record exact template version metadata."""
    from agents.coordinator import CoordinatorAgent
    from utils.section_retry import regenerate_failed_section

    coordinator = CoordinatorAgent()
    fake_analysis = {
        "resume_analysis": {
            "ats_score": 78,
            "summary": "Strong Python backend experience.",
            "strengths": ["Python", "SQL"],
            "weaknesses": ["Docker"],
            "grammar_suggestions": [],
            "formatting_suggestions": [],
            "project_feedback": "Good Flask API project.",
            "experience_feedback": "Clear project ownership.",
            "missing_skills": ["Docker"],
            "overall_recommendation": "Practice containerization.",
        },
        "job_match": {
            "match_percentage": 75,
            "matched_skills": ["Python", "SQL"],
            "missing_skills": ["Docker"],
            "required_certifications": [],
            "recommended_improvements": ["Containerize API."],
            "top_5_resume_changes": [],
        },
        "skill_gap": [],
        "learning_roadmap": [],
        "interview_questions": {"hr": [], "technical": [], "behavioral": []},
        "overall_recommendation_summary": "Ready for backend interviews.",
    }
    with patch("agents.coordinator.generate_json_response", return_value=fake_analysis):
        analysis_res = coordinator.analyze(
            resume_text="Jane Doe\nExperience\nBuilt Flask and SQL backend services for campus portal.",
            job_description="Backend Engineer requiring Python and SQL.",
            company_name="Acme Corp",
        )

    assert analysis_res["prompt_version"] == get_prompt_version("analysis")
    assert analysis_res["prompt_template"] == "analysis"
    assert analysis_res["prompt_versions"]["analysis"] == get_prompt_version("analysis")
    assert analysis_res["resume_analysis"]["prompt_version"] == get_prompt_version("analysis")

    record = {
        "id": "analysis-version-test-1",
        "resume_text": "Jane Doe built Python and Flask REST APIs with SQLite.",
        "job_description": "Backend Engineer",
        "company_name": "Acme Corp",
        "target_role": "Software Engineer",
    }
    mock_summary = {
        "strengths": ["Python"],
        "weaknesses": ["Docker"],
        "grammar_suggestions": [],
        "formatting_suggestions": [],
        "summary": "Strong backend foundations.",
    }
    with patch("utils.section_retry.generate_structured_json", return_value=mock_summary):
        db_key, _, ai_meta = regenerate_failed_section(record, "resume_analysis")

    assert db_key == "resume_analysis"
    assert ai_meta["prompt_version"] == get_prompt_version("summary")
    assert ai_meta["prompt_template"] == "summary"
