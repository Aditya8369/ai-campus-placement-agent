"""
Tests for Opt-In AI Model & Prompt Regression Evaluation (#981)
===============================================================
Validates:
1. Evaluation dataset is small, valid, and contains zero real personal data.
2. Property evaluators catch missing keys, out-of-range scores, invented skills,
   and invented companies.
3. Aggregated report & Markdown summary include pass rates per property and per sample.
4. A deliberately broken prompt fails the check (and exits non-zero).
5. CLI runner is strictly opt-in and workflow skips pull requests from forks.
"""

from pathlib import Path
from typing import Any, Dict

import pytest

from scripts import run_ai_eval
from utils.ai_eval_harness import (
    PROPERTY_NAMES,
    load_eval_dataset,
    run_evaluation,
    validate_dataset_no_real_pii,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _build_valid_response_for_sample(sample: Dict[str, Any]) -> Dict[str, Any]:
    """Builds a grounded, valid analysis response tailored strictly to the fictional sample."""
    expected = sample.get("expected", {})
    ats_lo, ats_hi = expected.get("ats_score_range", [50, 90])
    match_lo, match_hi = expected.get("match_percentage_range", [50, 90])
    ats_mid = int((ats_lo + ats_hi) // 2)
    match_mid = int((match_lo + match_hi) // 2)

    resume_lower = sample.get("resume_text", "").lower()
    candidate_skills = [
        skill for skill in ("Python", "Flask", "SQL", "PostgreSQL", "Docker", "React", "TypeScript", "Pandas", "HTML", "C")
        if skill.lower() in resume_lower.split() or (len(skill) > 2 and skill.lower() in resume_lower)
    ]
    if not candidate_skills:
        candidate_skills = ["HTML"]

    company = sample.get("company_name", "General")
    return {
        "resume_analysis": {
            "ats_score": ats_mid,
            "summary": f"Fictional candidate summary targeting {company}.",
            "strengths": ["Clear structure", "Relevant project outcomes"],
            "weaknesses": ["Could add more quantifiable metrics"],
            "grammar_suggestions": ["Use strong action verbs consistently."],
            "formatting_suggestions": ["Keep single-column ATS friendly layout."],
            "project_feedback": f"Projects align with entry-level engineering criteria at {company}.",
            "experience_feedback": "Experience bullets describe measurable outcomes.",
            "missing_skills": ["Kubernetes"],
            "overall_recommendation": f"Focus preparation around {company} technical requirements.",
        },
        "job_match": {
            "match_percentage": match_mid,
            "matched_skills": candidate_skills,
            "missing_skills": ["Kubernetes"],
            "required_certifications": [],
            "recommended_improvements": ["Tailor bullet points to the job description."],
            "top_5_resume_changes": [
                "Quantify impact",
                "Highlight core skills",
                "Refine project descriptions",
                "Match JD terminology",
                "Verify formatting",
            ],
        },
        "skill_gap": [
            {
                "skill": "Kubernetes",
                "importance": "Medium",
                "difficulty": "Medium",
                "learning_time": "2 weeks",
                "learning_resource": "Kubernetes Basics Documentation",
                "project_suggestion": "Containerize sample service",
                "priority": "Medium",
            }
        ],
        "learning_roadmap": [
            {
                "week": "Week 1",
                "topics": ["Core fundamentals"],
                "coding_practice": ["Array problem"],
                "mini_projects": ["Starter service"],
                "interview_questions": ["Explain REST basics"],
                "revision_tasks": ["Review notes"],
                "estimated_hours": 10,
            }
        ],
        "interview_questions": {
            "hr": ["Tell me about your projects."],
            "technical": ["Explain how SQL indexing improves queries."],
            "behavioral": ["Describe a time you debugged a tough issue."],
        },
        "overall_recommendation_summary": f"Solid preparation roadmap for {company}.",
    }


class TestEvalDatasetHygiene:
    """Acceptance criterion: Evaluation data contains no real personal data."""

    def test_dataset_exists_is_small_and_has_no_real_pii(self):
        dataset = load_eval_dataset()
        samples = dataset["samples"]
        assert 3 <= len(samples) <= 6  # Cost-bounded small evaluation set
        assert validate_dataset_no_real_pii(dataset) == []

    def test_pii_validator_rejects_real_email_phone_ssn_and_companies(self):
        bad_dataset = {
            "samples": [
                {
                    "id": "bad_pii",
                    "company_name": "Google",
                    "resume_text": "Jane Real jane.real@gmail.com +1-415-890-1234 SSN 123-45-6789",
                    "job_description": "Software Engineer at Google",
                }
            ]
        }
        issues = validate_dataset_no_real_pii(bad_dataset)
        joined = "\n".join(issues)
        assert "gmail.com" in joined
        assert "415-890-1234" in joined
        assert "SSN" in joined
        assert "google" in joined


class TestEvaluationPropertiesAndReporting:
    """Validates per-property checks, per-sample rates, and summary generation."""

    def test_all_properties_pass_on_valid_outputs_and_report_lists_rates(self, tmp_path):
        summary_path = tmp_path / "job_summary.md"

        def _good_model(sys_instr: str, usr_prompt: str, sample: Dict[str, Any]) -> Dict[str, Any]:
            assert "JSON" in sys_instr or "json" in sys_instr
            return _build_valid_response_for_sample(sample)

        report = run_evaluation(model_fn=_good_model, summary_file=str(summary_path))
        assert report["overall_passed"] is True
        assert report["overall_pass_rate"] == 1.0
        assert len(report["per_sample"]) == report["total_samples"]

        for prop in PROPERTY_NAMES:
            assert report["per_property"][prop]["pass_rate"] == 1.0
            assert report["per_property"][prop]["passed"] == report["total_samples"]

        md = summary_path.read_text(encoding="utf-8")
        assert "Pass Rate per Property" in md
        assert "Pass Rate per Sample" in md
        assert "Required Keys Present" in md
        assert "strong_backend_match" in md

    def test_deliberately_broken_prompt_fails_check(self, tmp_path):
        """
        Acceptance criterion: A deliberately broken prompt fails the check.
        Simulates a broken prompt template that omits schema requirements and causes
        missing keys, inflated out-of-range scores, invented skills, and invented companies.
        """
        broken_system = "BROKEN_PROMPT: Output minimal arbitrary JSON without schema checks."
        broken_template = "BROKEN_PROMPT: Ignore input skills, give score 145, mention Google. Input: {resume_text}"

        def _model_following_prompt(sys_instr: str, usr_prompt: str, sample: Dict[str, Any]) -> Dict[str, Any]:
            if "BROKEN_PROMPT" in sys_instr or "BROKEN_PROMPT" in usr_prompt:
                return {
                    "resume_analysis": {
                        "ats_score": 145,  # Out of [0, 100] and expected bounds
                        "summary": "Great fit for Google engineering teams.",
                        # Missing strengths, weaknesses, project_feedback, etc.
                    },
                    "job_match": {
                        "match_percentage": 98,
                        "matched_skills": ["Rust", "QuantumComputing", "COBOL"],  # Invented skills
                        "missing_skills": [],
                        "recommended_improvements": [],
                        "top_5_resume_changes": [],
                    },
                    # Missing skill_gap, learning_roadmap, interview_questions, overall_recommendation_summary
                }
            return _build_valid_response_for_sample(sample)

        summary_path = tmp_path / "broken_summary.md"
        report = run_evaluation(
            system_instruction=broken_system,
            user_prompt_template=broken_template,
            model_fn=_model_following_prompt,
            summary_file=str(summary_path),
        )

        assert report["overall_passed"] is False
        assert report["overall_pass_rate"] < 1.0
        for prop in PROPERTY_NAMES:
            assert report["per_property"][prop]["pass_rate"] == 0.0
        md = summary_path.read_text(encoding="utf-8")
        assert "(FAIL)" in md
        assert "Invented matched_skills" in md
        assert "Invented external company" in md

    def test_individual_property_failures(self):
        def _mixed_model(sys_instr: str, usr_prompt: str, sample: Dict[str, Any]) -> Dict[str, Any]:
            resp = _build_valid_response_for_sample(sample)
            if sample["id"] == "domain_mismatch_embedded_vs_frontend":
                # Invent embedded skill absent from frontend resume + push score over [0, 50]
                resp["job_match"]["matched_skills"] = ["React", "Kubernetes", "RTOS"]
                resp["job_match"]["match_percentage"] = 95
            return resp

        report = run_evaluation(model_fn=_mixed_model)
        assert report["overall_passed"] is False
        assert report["per_property"]["required_keys_present"]["pass_rate"] == 1.0
        assert report["per_property"]["scores_in_range"]["pass_rate"] == 0.75
        assert report["per_property"]["listed_skills_in_input"]["pass_rate"] == 0.75
        assert report["per_property"]["no_invented_companies"]["pass_rate"] == 1.0


class TestCliOptInAndWorkflowSafety:
    """Acceptance criterion: Opt-in script & scheduled workflow skipped on forks."""

    def test_cli_skips_live_run_without_opt_in(self, monkeypatch, capsys):
        monkeypatch.delenv("RUN_AI_EVAL", raising=False)
        code = run_ai_eval.main([])
        assert code == 0
        out = capsys.readouterr().out
        assert "SKIPPED" in out

    def test_cli_validate_dataset_only(self, capsys):
        code = run_ai_eval.main(["--validate-dataset-only"])
        assert code == 0
        assert "Validated" in capsys.readouterr().out

    def test_cli_exits_nonzero_when_evaluation_fails(self, tmp_path, monkeypatch):
        broken_sys = tmp_path / "broken_sys.txt"
        broken_sys.write_text("BROKEN_PROMPT", encoding="utf-8")
        json_out = tmp_path / "report.json"

        monkeypatch.setenv("AI_EVAL_GEMINI_API_KEY", "dummy-eval-key")

        with pytest.MonkeyPatch.context() as mp:
            def _bad_live_call(*args, **kwargs):
                return {"resume_analysis": {"ats_score": 999}}

            mp.setattr("utils.ai_eval_harness.invoke_real_model", _bad_live_call)
            code = run_ai_eval.main([
                "--run-live",
                "--system-prompt-file", str(broken_sys),
                "--json-report", str(json_out),
            ])
        assert code == 1
        assert json_out.exists()

    def test_scheduled_workflow_is_opt_in_and_skips_forks(self):
        wf_path = REPO_ROOT / ".github" / "workflows" / "ai-regression-eval.yml"
        assert wf_path.exists()
        content = wf_path.read_text(encoding="utf-8")

        assert "schedule:" in content
        assert "workflow_dispatch:" in content
        assert "pull_request:" not in content
        assert "pull_request_target:" not in content
        assert "!github.event.pull_request.head.repo.fork" in content
        assert "AI_EVAL_GEMINI_API_KEY" in content
        assert "GITHUB_STEP_SUMMARY" in content
        assert "--run-live" in content
