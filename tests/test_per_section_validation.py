import unittest
from pathlib import Path

import jinja2
import jsonschema

from agents.coordinator_schema import (
    AGENT_BLOCK_JSON_SCHEMAS,
    DEFAULT_INTERVIEW_QUESTIONS,
    DEFAULT_JOB_MATCH,
    DEFAULT_OVERALL_SUMMARY,
    DEFAULT_RESUME_ANALYSIS,
    InterviewQuestionsSchema,
    JobMatchSchema,
    OverallRecommendationSummarySchema,
    ResumeAnalysisSchema,
    RoadmapWeekSchema,
    SkillGapItemSchema,
    get_agent_block_schemas,
    validate_agent_block,
    validate_coordinator_payload,
    validate_coordinator_payload_with_errors,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _valid_payload():
    return {
        "resume_analysis": {
            "ats_score": 84,
            "summary": "Strong backend fundamentals with Flask and PostgreSQL.",
            "strengths": ["Built REST APIs with automated tests"],
            "weaknesses": ["Limited distributed caching experience"],
            "grammar_suggestions": [],
            "formatting_suggestions": ["Move Skills section above Education"],
            "project_feedback": "Good quantifiable impact.",
            "experience_feedback": "Clear internship bullets.",
            "missing_skills": ["Redis"],
            "overall_recommendation": "Highlight API latency benchmarks.",
        },
        "job_match": {
            "match_percentage": 76,
            "matched_skills": ["Python", "SQL", "Flask"],
            "missing_skills": ["Redis", "Docker"],
            "required_certifications": [],
            "recommended_improvements": ["Containerize Flask backend"],
            "top_5_resume_changes": ["Add Dockerized deployment milestone"],
        },
        "skill_gap": [
            {
                "skill": "Docker",
                "importance": "High",
                "difficulty": "Medium",
                "learning_time": "1 week",
                "learning_resource": "Docker Official Guide",
                "project_suggestion": "Containerize existing REST service",
                "priority": "High",
            }
        ],
        "learning_roadmap": [
            {
                "week": "Week 1",
                "topics": ["Docker Images & Compose"],
                "coding_practice": ["Two-pointer problems"],
                "mini_projects": ["Dockerize Flask + Postgres app"],
                "interview_questions": ["How do multi-stage Docker builds shrink image size?"],
                "revision_tasks": ["Review SQL indexing"],
                "estimated_hours": 10,
            }
        ],
        "interview_questions": {
            "hr": ["Why do you want to join ExampleCorp?"],
            "technical": ["Explain database connection pooling."],
            "behavioral": ["Tell me about debugging an outage."],
        },
        "overall_recommendation_summary": "Ready for backend intern interviews with targeted Docker practice.",
    }


def _render_dashboard_html(results_dict, analysis_id="analysis-partial-1505"):
    loader = jinja2.FileSystemLoader(str(PROJECT_ROOT / "templates"))
    env = jinja2.Environment(
        loader=loader,
        autoescape=True,
        undefined=jinja2.ChainableUndefined,
    )
    for filter_name in (
        "format_date_ist",
        "format_datetime_ist",
        "format_time_ist",
        "format_inr",
        "format_lpa",
        "format_crore",
        "format_inr_words",
        "safe_notes",
        "safe_text",
        "sanitize_html",
        "safe_markdown",
        "render_safe_markdown",
        "safe_url",
        "is_safe_url",
        "safe_break",
    ):
        env.filters[filter_name] = lambda val, *a, **kw: "" if val is None else str(val)
    env.globals["url_for"] = lambda endpoint, **kwargs: f"/{endpoint}"
    env.globals["csrf_token"] = lambda: "test-csrf-token"
    env.globals["session"] = {}
    env.globals["request"] = type(
        "Req",
        (),
        {
            "path": f"/dashboard/{analysis_id}",
            "url": f"http://localhost/dashboard/{analysis_id}",
            "host_url": "http://localhost/",
            "args": {},
        },
    )()
    env.globals["branding"] = {
        "primary_color": "#1a73e8",
        "short_name": "AI Campus",
        "product_name": "AI Campus Placement Agent",
    }

    template = env.get_template("dashboard.html")
    analysis_record = {
        "id": analysis_id,
        "company_name": "ExampleCorp",
        "resume_filename": "Aarav_Resume.pdf",
        "created_at": "2026-12-11 10:00:00",
        "results": results_dict,
    }
    resume_block = results_dict.get("resume_analysis") or {}
    job_block = results_dict.get("job_match") or {}
    gap_list = results_dict.get("skill_gap") or []
    readiness_summary = {
        "ats_score": resume_block.get("ats_score", 0),
        "match_percentage": job_block.get("match_percentage", 0),
        "has_custom_jd": True,
        "skill_gaps_count": len(gap_list),
        "readiness_status": "Good Match",
        "readiness_badge": "success",
        "readiness_icon": "fa-circle-check",
        "status_summary": "Validated partial analysis",
        "target_ats": 75,
        "target_match": 75,
        "top_recommendations": [],
        "score_explanations": {},
        "ats_breakdown": None,
    }
    return template.render(
        analysis=analysis_record,
        analysis_id=analysis_id,
        readiness_summary=readiness_summary,
        is_cached=False,
        is_demo=False,
        versions=[],
        current_version=1,
        previous_record=None,
        delta_data={
            "has_previous": False,
            "badge_class": "secondary",
            "badge_text": "Baseline Run",
            "ats_delta": 0,
            "ats_current": resume_block.get("ats_score", 0),
            "ats_previous": None,
            "match_delta": 0,
            "match_current": job_block.get("match_percentage", 0),
            "match_previous": None,
            "gap_delta": 0,
            "gaps_current": len(gap_list),
            "gaps_previous": None,
            "skills_added": [],
            "skills_resolved": [],
        },
        trend_series=[],
        trend_series_json="[]",
        skills_comparison={},
        skills_comparison_json="{}",
        skill_evidence={},
        skill_evidence_json="{}",
        skill_gap_resources={},
        analysis_annotations=[],
        keyword_highlighter={},
        skill_radar={"labels": [], "resume_series": [], "target_role_series": []},
        skill_radar_json='{"labels": [], "resume_series": [], "target_role_series": []}',
        score_explanations={},
        comparison={"has_previous": False},
        comparison_json='{"has_previous": false}',
        supported_roles=[],
        available_roles=[],
        selected_role_id=None,
        role_gap_analysis=None,
        role_gap_analysis_json="null",
        streak=None,
        aptitude_summary=None,
        bullet_rewrites=[],
        format_compatibility=None,
        format_compatibility_json="null",
        ats_confidence=None,
        ats_confidence_json="null",
        resume_evidence=None,
        resume_evidence_json="null",
        initial_outreach={},
        initial_outreach_json="{}",
        initial_role_prep={},
        initial_role_prep_json="{}",
        initial_timeline_roadmap={},
        initial_timeline_roadmap_json="{}",
        initial_self_intro={
            "scripts": {
                "30s": {"estimated_speaking_time": "30s", "word_count": 75, "focus": "", "script": ""},
                "60s": {"estimated_speaking_time": "60s", "word_count": 150, "focus": "", "script": ""},
                "90s": {"estimated_speaking_time": "90s", "word_count": 225, "focus": "", "script": ""},
            }
        },
        initial_self_intro_json='{"scripts": {}}',
        verified_skill_lookup={},
        get_verified_badge=lambda *a, **kw: None,
        portfolio_recommendations=[],
        portfolio_recommendations_json="[]",
        study_weekly_data={},
        study_weekly_data_json="{}",
        active_study_session=None,
        active_study_session_json="null",
        drive_reminder=None,
    )


class TestAgentBlockSchemas(unittest.TestCase):
    def test_json_schemas_and_models_define_all_agent_blocks(self):
        schemas = get_agent_block_schemas()
        expected_blocks = (
            "resume_analysis",
            "job_match",
            "skill_gap",
            "learning_roadmap",
            "interview_questions",
            "overall_recommendation_summary",
        )
        valid_data = _valid_payload()
        for block in expected_blocks:
            self.assertIn(block, AGENT_BLOCK_JSON_SCHEMAS)
            self.assertIn(block, schemas)
            jsonschema.validate(instance=valid_data[block], schema=AGENT_BLOCK_JSON_SCHEMAS[block])

        # Verify model classes exist for each block
        for cls in (
            ResumeAnalysisSchema,
            JobMatchSchema,
            SkillGapItemSchema,
            RoadmapWeekSchema,
            InterviewQuestionsSchema,
            OverallRecommendationSummarySchema,
        ):
            self.assertTrue(hasattr(cls, "model_validate"))


class TestPerSectionDegradation(unittest.TestCase):
    def test_valid_payload_marks_every_section_available(self):
        sanitized, status, errors = validate_coordinator_payload_with_errors(_valid_payload())
        self.assertTrue(all(v == "available" for v in status.values()))
        self.assertEqual(errors, {})
        self.assertEqual(sanitized["resume_analysis"]["ats_score"], 84)
        self.assertEqual(sanitized["job_match"]["match_percentage"], 76)
        self.assertEqual(sanitized["skill_gap"][0]["skill"], "Docker")

    def test_missing_keys_degrade_only_missing_sections(self):
        partial = _valid_payload()
        del partial["job_match"]
        del partial["skill_gap"]

        sanitized, status = validate_coordinator_payload(partial)

        self.assertEqual(status["resume_analysis"], "available")
        self.assertEqual(status["learning_roadmap"], "available")
        self.assertEqual(status["interview_questions"], "available")
        self.assertEqual(status["overall_recommendation_summary"], "available")

        self.assertEqual(status["job_match"], "unavailable")
        self.assertEqual(status["skill_gap"], "unavailable")
        self.assertEqual(sanitized["job_match"]["match_percentage"], DEFAULT_JOB_MATCH["match_percentage"])
        self.assertEqual(sanitized["skill_gap"], [])
        self.assertEqual(sanitized["learning_roadmap"][0]["week"], "Week 1")

    def test_wrong_types_and_booleans_degrade_only_invalid_sections(self):
        malformed = _valid_payload()
        malformed["resume_analysis"] = {"ats_score": True, "summary": "ok"}
        malformed["learning_roadmap"] = "Week 1: learn python"
        malformed["interview_questions"] = {"hr": 123, "technical": ["Valid Q"]}
        malformed["overall_recommendation_summary"] = ["not", "a", "string"]

        sanitized, status, errors = validate_coordinator_payload_with_errors(malformed)

        # Valid blocks remain intact
        self.assertEqual(status["job_match"], "available")
        self.assertEqual(status["skill_gap"], "available")
        self.assertEqual(sanitized["job_match"]["match_percentage"], 76)

        # Wrong-type blocks degrade independently
        self.assertEqual(status["resume_analysis"], "unavailable")
        self.assertEqual(sanitized["resume_analysis"]["ats_score"], DEFAULT_RESUME_ANALYSIS["ats_score"])
        self.assertEqual(status["learning_roadmap"], "unavailable")
        self.assertEqual(sanitized["learning_roadmap"], [])
        self.assertEqual(status["interview_questions"], "unavailable")
        self.assertEqual(sanitized["interview_questions"], DEFAULT_INTERVIEW_QUESTIONS)
        self.assertEqual(status["overall_recommendation_summary"], "unavailable")
        self.assertEqual(sanitized["overall_recommendation_summary"], DEFAULT_OVERALL_SUMMARY)
        self.assertIn("resume_analysis", errors)
        self.assertIn("learning_roadmap", errors)

    def test_empty_arrays_degrade_per_section_while_valid_sections_survive(self):
        # 1) Empty skill_gap array and empty interview_questions arrays
        payload = _valid_payload()
        payload["skill_gap"] = []
        payload["interview_questions"] = {"hr": [], "technical": [], "behavioral": []}

        sanitized, status = validate_coordinator_payload(payload)
        self.assertEqual(status["resume_analysis"], "available")
        self.assertEqual(status["job_match"], "available")
        self.assertEqual(status["learning_roadmap"], "available")
        self.assertEqual(status["overall_recommendation_summary"], "available")
        self.assertEqual(status["skill_gap"], "unavailable")
        self.assertEqual(status["interview_questions"], "unavailable")
        self.assertEqual(sanitized["interview_questions"], DEFAULT_INTERVIEW_QUESTIONS)

        # 2) Empty arrays inside job_match & empty weeks inside learning_roadmap
        payload2 = _valid_payload()
        payload2["job_match"] = {
            "match_percentage": 55,
            "matched_skills": [],
            "missing_skills": [],
            "required_certifications": [],
            "recommended_improvements": [],
            "top_5_resume_changes": [],
        }
        payload2["learning_roadmap"] = [
            {
                "week": "Week 1",
                "topics": [],
                "coding_practice": [],
                "mini_projects": [],
                "interview_questions": [],
                "revision_tasks": [],
            }
        ]
        payload2["resume_analysis"] = {
            "ats_score": 80,
            "summary": "",
            "strengths": [],
            "weaknesses": [],
            "grammar_suggestions": [],
            "formatting_suggestions": [],
            "missing_skills": [],
        }

        sanitized2, status2 = validate_coordinator_payload(payload2)
        self.assertEqual(status2["job_match"], "unavailable")
        self.assertEqual(status2["learning_roadmap"], "unavailable")
        self.assertEqual(status2["resume_analysis"], "unavailable")
        self.assertEqual(status2["skill_gap"], "available")
        self.assertEqual(status2["interview_questions"], "available")
        self.assertEqual(sanitized2["skill_gap"][0]["skill"], "Docker")

    def test_non_dict_root_degrades_all_sections_safely(self):
        for bad_root in ("corrupted text", ["unexpected", "list"], None, 42):
            ok, _, _ = validate_agent_block("skill_gap", [])
            self.assertFalse(ok)
            sanitized, status = validate_coordinator_payload(bad_root)
            self.assertTrue(all(v == "unavailable" for v in status.values()))
            self.assertIn("resume_analysis", sanitized)


class TestDashboardPerSectionRetryNoticeRendering(unittest.TestCase):
    def test_only_invalid_section_shows_retry_notice_and_valid_sections_render(self):
        partial = _valid_payload()
        partial["job_match"] = "malformed_string"
        sanitized, status, errors = validate_coordinator_payload_with_errors(partial)
        sanitized["section_status"] = status
        sanitized["section_errors"] = errors
        sanitized["conflicts"] = []

        html = _render_dashboard_html(sanitized)

        # Overall partial indicator present
        self.assertIn("Partial Analysis", html)

        # Retry notice appears ONLY for the invalid job_match section
        self.assertIn('data-retry-section="job_match"', html)
        self.assertIn("Job matching details could not be validated", html)

        # Valid sections render real content and have NO retry notice rendered
        self.assertIn("Built REST APIs with automated tests", html)
        self.assertIn("Docker", html)
        self.assertIn("Docker Images &amp; Compose", html)

        self.assertNotIn('data-retry-section="resume_analysis"', html)
        self.assertNotIn('data-retry-section="skill_gaps"', html)
        self.assertNotIn('data-retry-section="roadmap"', html)
        self.assertNotIn('data-retry-section="interview_questions"', html)

    def test_empty_arrays_render_retry_notices_only_for_empty_sections(self):
        partial = _valid_payload()
        partial["skill_gap"] = []
        partial["interview_questions"] = {"hr": [], "technical": [], "behavioral": []}

        sanitized, status, errors = validate_coordinator_payload_with_errors(partial)
        sanitized["section_status"] = status
        sanitized["section_errors"] = errors
        sanitized["conflicts"] = []

        html = _render_dashboard_html(sanitized)

        self.assertIn('data-retry-section="skill_gaps"', html)
        self.assertIn('data-retry-section="interview_questions"', html)
        self.assertNotIn('data-retry-section="resume_analysis"', html)
        self.assertNotIn('data-retry-section="job_match"', html)
        self.assertNotIn('data-retry-section="roadmap"', html)

        # Valid sections still display real content
        self.assertIn("Built REST APIs with automated tests", html)
        self.assertIn("Add Dockerized deployment milestone", html)
        self.assertIn("Docker Images &amp; Compose", html)


if __name__ == "__main__":
    unittest.main()
