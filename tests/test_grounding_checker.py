"""
Unit & Integration Tests for AI Output Grounding Check (#982)
=============================================================
Covers all acceptance criteria:
1. Ungrounded skills, numbers/achievements, and employer names are flagged with
   a visible 'not found in your resume' note without silently removing content.
2. Grounded items are NEVER flagged (including realistic variations: skill aliases
   via data/skill_aliases.json like JS/JavaScript, Postgres/PostgreSQL, k8s/Kubernetes,
   ReactJS/React, number formatting like 10k/10,000, 35%/35.0%, word 'ten'/'10',
   corporate suffixes 'Acme Corp'/'Acme').
3. Strictly deterministic: never calls any AI service.
4. Integrated cleanly across summary (`CoordinatorAgent`), bullet rewriting
   (`BulletOptimizerAgent` & `bullet_rewriter`), and cover letter generation
   (`OutreachGeneratorAgent`), with privacy-safe count-only monitoring logs.
"""

import logging
from unittest.mock import patch

import pytest

from agents.bullet_agent import BulletOptimizerAgent
from agents.coordinator import CoordinatorAgent
from agents.outreach_agent import OutreachGeneratorAgent
from utils.grounding_checker import (
    NOT_FOUND_NOTE,
    check_bullet_grounding,
    check_cover_letter_grounding,
    check_summary_grounding,
    get_grounding_monitoring_metrics,
    reset_grounding_monitoring_metrics,
)


SAMPLE_RESUME = """
Aarav Placeholder
aarav@example.com | +1-555-0101

EXPERIENCE
Software Engineering Intern | Bluepine Systems | May 2025 - Aug 2025
- Built REST APIs using Python, Flask, and Postgres serving 10,000+ monthly requests.
- Reduced database latency by 35% through SQL query optimization.
- Led a team of ten contributors on campus tooling using ReactJS and k8s.

EDUCATION
B.Tech Computer Science, Example Institute of Technology (2022 - 2026)
"""

SAMPLE_JD = """
Backend Software Engineer at Northstar Cloud Labs
Requirements: Python, PostgreSQL, REST APIs, Kubernetes, Docker, GraphQL.
"""


@pytest.fixture(autouse=True)
def clean_grounding_metrics():
    reset_grounding_monitoring_metrics()
    yield
    reset_grounding_monitoring_metrics()


class TestSkillGroundingAndAliases:
    """Tests skill claim detection and realistic alias matching without false flags."""

    def test_ungrounded_skills_are_flagged_with_visible_note(self):
        ai_out = "Built microservices with Docker and GraphQL for distributed deployments."
        res = check_bullet_grounding(ai_out, resume_text=SAMPLE_RESUME)

        assert res["is_grounded"] is False
        assert "Docker" in res["ungrounded_skills"]
        assert "GraphQL" in res["ungrounded_skills"]
        assert res["counts"]["skills"] == 2
        # Original text preserved, visibly annotated
        assert "Docker" in res["text"]
        assert "GraphQL" in res["text"]
        assert NOT_FOUND_NOTE in res["text"]

    def test_grounded_skill_variations_via_alias_map_are_never_flagged(self):
        # Resume has Postgres, ReactJS, k8s, REST APIs, Python; AI uses canonical/variant spellings
        ai_out = (
            "Engineered scalable services in Python and PostgreSQL with RESTful APIs, "
            "React frontend integration, and Kubernetes orchestration."
        )
        res = check_cover_letter_grounding(
            ai_out,
            resume_text=SAMPLE_RESUME,
            job_description=SAMPLE_JD,
            target_company="Northstar Cloud Labs",
        )
        assert res["ungrounded_skills"] == []
        assert res["is_grounded"] is True
        assert NOT_FOUND_NOTE not in res["text"]


class TestNumberAndAchievementGrounding:
    """Tests numeric achievement extraction, formatting variations, and hallucination detection."""

    def test_ungrounded_numbers_like_team_of_10_or_45_pct_are_flagged(self):
        resume_without_10 = """
        Software Intern at Bluepine Systems
        - Built Python and Flask endpoints for student portal.
        - Processed 500 records daily in SQL.
        """
        ai_out = "Led a team of 10 engineers and improved throughput by 45% across 15,000+ users."
        res = check_bullet_grounding(ai_out, resume_text=resume_without_10)

        assert res["is_grounded"] is False
        assert "10" in res["ungrounded_numbers"]
        assert "45%" in res["ungrounded_numbers"]
        assert "15,000+" in res["ungrounded_numbers"]
        assert res["counts"]["numbers"] == 3
        assert NOT_FOUND_NOTE in res["text"]

    def test_grounded_number_variations_are_never_flagged(self):
        # Resume has: 10,000+, 35%, team of ten, 2025, 2026
        ai_out = (
            "Managed 10 engineers (ten total) and delivered 35.0% faster queries serving 10k requests in 2025."
        )
        res = check_bullet_grounding(ai_out, resume_text=SAMPLE_RESUME)
        assert res["ungrounded_numbers"] == []
        assert res["is_grounded"] is True

    def test_bracketed_placeholders_and_calendar_years_are_not_flagged(self):
        ai_out = "Engineered Python API in 2025, reducing latency by [X%] for [number]+ users."
        res = check_bullet_grounding(ai_out, resume_text="Built Python API in 2025.")
        assert res["ungrounded_numbers"] == []
        assert res["is_grounded"] is True


class TestEmployerGrounding:
    """Tests employer name extraction and grounding across resume and target JD."""

    def test_invented_employer_names_are_flagged(self):
        ai_out = "During my previous internship at Google and Amazon, I optimized Python backends."
        res = check_cover_letter_grounding(
            ai_out,
            resume_text=SAMPLE_RESUME,
            job_description=SAMPLE_JD,
            target_company="Northstar Cloud Labs",
        )
        assert res["is_grounded"] is False
        assert "Google" in res["ungrounded_employers"]
        assert "Amazon" in res["ungrounded_employers"]
        assert res["counts"]["employers"] == 2
        assert NOT_FOUND_NOTE in res["text"]

    def test_resume_and_target_employers_with_variations_are_grounded(self):
        ai_out = (
            "After contributing at Bluepine Systems Inc., I am excited to apply to Northstar Cloud Labs."
        )
        res = check_cover_letter_grounding(
            ai_out,
            resume_text=SAMPLE_RESUME,
            job_description=SAMPLE_JD,
            target_company="Northstar Cloud Labs",
        )
        assert res["ungrounded_employers"] == []
        assert res["is_grounded"] is True

    def test_bullet_rewriter_flags_external_company_absent_from_resume(self):
        ai_out = "Optimized Python APIs at Stripe."
        res = check_bullet_grounding(ai_out, resume_text=SAMPLE_RESUME)
        assert "Stripe" in res["ungrounded_employers"]
        assert res["is_grounded"] is False


class TestPrivacySafeMonitoringAndNoAICalls:
    """Tests count-only monitoring logs (no PII/text) and zero AI service calls."""

    def test_check_never_calls_ai_service(self):
        with patch("utils.gemini.generate_json_response", side_effect=AssertionError("AI must not be called")):
            res = check_summary_grounding(
                "Candidate knows Rust and led a team of 10 at Google.",
                resume_text=SAMPLE_RESUME,
                job_description=SAMPLE_JD,
                target_company="Northstar Cloud Labs",
            )
            assert res["is_grounded"] is False

    def test_monitoring_logs_counts_without_storing_text(self, caplog):
        secret_resume = "UniqueCandidateName_XYZ worked at ConfidentialEmployer_99 with Python."
        secret_claim = "Led a team of 12 using Rust at SecretHallucinatedCompany_88."

        with caplog.at_level(logging.WARNING):
            res = check_bullet_grounding(secret_claim, resume_text=secret_resume)

        assert res["is_grounded"] is False
        metrics = get_grounding_monitoring_metrics()
        assert metrics["checks_run"] == 1
        assert metrics["outputs_flagged"] == 1
        assert metrics["ungrounded_skills_count"] >= 1
        assert metrics["ungrounded_numbers_count"] >= 1
        assert metrics["by_output_type"]["bullet"]["flagged"] == 1

        # Logs and metrics must strictly contain counts only, never resume or claim text
        assert "UniqueCandidateName_XYZ" not in caplog.text
        assert "ConfidentialEmployer_99" not in caplog.text
        assert "Rust" not in caplog.text
        assert "SecretHallucinatedCompany_88" not in caplog.text


class TestAgentAndPipelineIntegrations:
    """Verifies summary, bullet, and cover letter generators run the grounding check."""

    def test_bullet_agent_flags_ungrounded_claims_in_rewrites(self):
        agent = BulletOptimizerAgent()
        with patch("agents.bullet_agent.config.GEMINI_API_KEY", "fake-key"), \
             patch("agents.bullet_agent.generate_json_response", return_value={
                 "rewrites": [
                     {"flavor_id": "metric", "rewritten_bullet": "Led a team of 10 engineers building Kubernetes pipelines.", "impact_score_boost": 20},
                     {"flavor_id": "technical", "rewritten_bullet": "Engineered Python backend modules.", "impact_score_boost": 15},
                     {"flavor_id": "leadership", "rewritten_bullet": "Collaborated on Python backend modules.", "impact_score_boost": 10},
                 ]
             }):
            res = agent.optimize_bullet("Worked on Python backend modules.")

        assert res["success"] is True
        assert res["has_ungrounded_claims"] is True
        first = res["rewrites"][0]
        assert first["grounding_check"]["is_grounded"] is False
        assert NOT_FOUND_NOTE in first["rewritten_bullet"]
        assert "10" in first["grounding_check"]["ungrounded_numbers"]
        assert "Kubernetes" in first["grounding_check"]["ungrounded_skills"]

    def test_cover_letter_generation_flags_ungrounded_claims(self):
        agent = OutreachGeneratorAgent()
        fake_ai_letter = {
            "cover_letter": (
                "Dear Hiring Team at Northstar Cloud Labs,\n\n"
                "With my background at Google leading a team of 10 engineers, I bring deep Kubernetes and Python skills.\n\n"
                "I built scalable REST APIs and look forward to contributing to your engineering goals.\n\n"
                "Best regards,\nAarav"
            ),
            "matched_skills": ["Python"],
        }
        resume_min = "Aarav Placeholder\nSkills: Python, Flask, REST APIs.\nExperience: Software Intern at Bluepine Systems."
        with patch("agents.outreach_agent.generate_json_response", return_value=fake_ai_letter):
            res = agent.generate_tailored_cover_letter(
                resume_text=resume_min,
                job_description=SAMPLE_JD,
                company_name="Northstar Cloud Labs",
            )

        assert res["success"] is True
        assert res["grounding_check"]["is_grounded"] is False
        assert NOT_FOUND_NOTE in res["cover_letter"]
        assert "Google" in res["grounding_check"]["ungrounded_employers"]
        assert "10" in res["grounding_check"]["ungrounded_numbers"]
        assert "Kubernetes" in res["grounding_check"]["ungrounded_skills"]

    def test_coordinator_summary_grounding_check(self):
        coord = CoordinatorAgent()
        processed_resume = {
            "summary": "Experienced engineer at Google who led a team of 10 with Rust.",
            "overall_recommendation": "Consider adding Docker for cloud readiness.",
        }
        overall, audit = coord._apply_summary_grounding(
            processed_resume=processed_resume,
            overall_summary="Candidate worked with Python and Postgres at Bluepine Systems.",
            resume_text=SAMPLE_RESUME,
            job_description=SAMPLE_JD,
            company_name="Northstar Cloud Labs",
        )
        assert audit["is_grounded"] is False
        assert NOT_FOUND_NOTE in processed_resume["summary"]
        assert "Google" in processed_resume["grounding_check"]["ungrounded_employers"]
        assert "10" in processed_resume["grounding_check"]["ungrounded_numbers"]
        assert "Rust" in processed_resume["grounding_check"]["ungrounded_skills"]
        # Advisory gap wording in overall_recommendation ("adding Docker") should not trigger false flag
        assert NOT_FOUND_NOTE not in processed_resume["overall_recommendation"]
        # Grounded overall summary using Postgres (alias of PostgreSQL) stays unflagged
        assert NOT_FOUND_NOTE not in overall
