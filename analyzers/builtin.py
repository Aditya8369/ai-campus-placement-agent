"""Built-in placement analyzers wrapped behind the shared BaseAnalyzer interface."""

from __future__ import annotations

from typing import Any, Dict, Tuple

from analyzers.base import BaseAnalyzer
from analyzers.registry import register_analyzer


@register_analyzer
class ResumeAnalyzer(BaseAnalyzer):
    name = "resume_analysis"
    required_inputs: Tuple[str, ...] = ("validated_blocks",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("ats_score", "summary", "strengths", "weaknesses"),
    }

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        agent = context.get("resume_agent")
        if agent is None:
            from agents.resume_agent import ResumeAgent
            agent = ResumeAgent()

        section_status = context.get("section_status") or {}
        block = context["validated_blocks"].get("resume_analysis", {})
        processed = agent.process(block)
        processed["status"] = section_status.get(self.name, "available")
        return processed


@register_analyzer
class JobMatchAnalyzer(BaseAnalyzer):
    name = "job_match"
    required_inputs: Tuple[str, ...] = ("validated_blocks",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("match_percentage", "matched_skills", "missing_skills"),
    }

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        on_progress = context.get("on_progress")
        company_name = context.get("company_name", "General")
        if on_progress:
            on_progress(
                "step3",
                "JobMatchAgent",
                f"Benchmarking technical capabilities against {company_name} hiring criteria...",
                50,
            )

        agent = context.get("job_match_agent")
        if agent is None:
            from agents.job_match_agent import JobMatchAgent
            agent = JobMatchAgent()

        processed_resume = (context.get("processed_results") or {}).get("resume_analysis") or {}
        ats_score = processed_resume.get("ats_score", 70)
        section_status = context.get("section_status") or {}
        block = context["validated_blocks"].get("job_match", {})

        processed = agent.process(
            block,
            company_name=company_name,
            ats_score=ats_score,
        )
        processed["status"] = section_status.get(self.name, "available")
        return processed


@register_analyzer
class SkillGapAnalyzer(BaseAnalyzer):
    name = "skill_gap"
    required_inputs: Tuple[str, ...] = ("validated_blocks",)
    result_schema: Dict[str, Any] = {"type": list}

    def run(self, context: Dict[str, Any]) -> Any:
        on_progress = context.get("on_progress")
        if on_progress:
            on_progress(
                "step4",
                "SkillGapAgent",
                "Detecting critical skill deficiencies and recommending portfolio projects...",
                65,
            )

        agent = context.get("skill_gap_agent")
        if agent is None:
            from agents.skill_gap_agent import SkillGapAgent
            agent = SkillGapAgent()

        block = context["validated_blocks"].get("skill_gap", [])
        return agent.process(block)


@register_analyzer
class RoadmapAnalyzer(BaseAnalyzer):
    name = "learning_roadmap"
    required_inputs: Tuple[str, ...] = ("validated_blocks",)
    result_schema: Dict[str, Any] = {"type": list}

    def run(self, context: Dict[str, Any]) -> Any:
        on_progress = context.get("on_progress")
        if on_progress:
            on_progress(
                "step5",
                "RoadmapAgent",
                "Constructing tailored 6-week progressive placement preparation roadmap...",
                80,
            )

        agent = context.get("roadmap_agent")
        if agent is None:
            from agents.roadmap_agent import RoadmapAgent
            agent = RoadmapAgent()

        block = context["validated_blocks"].get("learning_roadmap", [])
        return agent.process(block)


@register_analyzer
class InterviewAnalyzer(BaseAnalyzer):
    name = "interview_questions"
    required_inputs: Tuple[str, ...] = ("validated_blocks",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("hr", "technical", "behavioral"),
    }

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        on_progress = context.get("on_progress")
        company_name = context.get("company_name", "General")
        if on_progress:
            on_progress(
                "step6",
                "InterviewAgent",
                f"Synthesizing customized Technical, HR, and Behavioral questions for {company_name}...",
                90,
            )

        agent = context.get("interview_agent")
        if agent is None:
            from agents.interview_agent import InterviewAgent
            agent = InterviewAgent()

        section_status = context.get("section_status") or {}
        block = context["validated_blocks"].get("interview_questions", {})
        processed = agent.process(block)
        processed["status"] = section_status.get(self.name, "available")
        return processed


@register_analyzer
class SkillEvidenceAnalyzer(BaseAnalyzer):
    name = "skill_evidence_mapping"
    required_inputs: Tuple[str, ...] = ("resume_text",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("total_skills", "evidence_score", "skills"),
    }

    def default_fallback(self) -> Dict[str, Any]:
        return {
            "total_skills": 0,
            "supported_skills_count": 0,
            "unsupported_skills_count": 0,
            "partial_skills_count": 0,
            "evidence_score": 100,
            "summary": "Skill evidence mapping could not be evaluated.",
            "skills": [],
        }

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        from utils.skill_evidence_mapper import map_skill_evidence

        processed_job_match = (context.get("processed_results") or {}).get("job_match") or {}
        matched_skills_list = processed_job_match.get("matched_skills") or []
        return map_skill_evidence(
            resume_text=context["resume_text"],
            target_skills=matched_skills_list or None,
        )


@register_analyzer
class AtsScoreAnalyzer(BaseAnalyzer):
    name = "ats_breakdown"
    required_inputs: Tuple[str, ...] = ("resume_text",)
    result_schema: Dict[str, Any] = {
        "type": dict,
        "required_keys": ("total_score",),
        "nullable": True,
    }

    def default_fallback(self) -> Any:
        return None

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        from utils.ats_score_service import evaluate_resume_ats_score

        target_text = context["resume_text"] or context.get("sanitized_resume", "")
        ats_breakdown = evaluate_resume_ats_score(target_text)
        processed_resume = (context.get("processed_results") or {}).get("resume_analysis")
        if isinstance(processed_resume, dict) and isinstance(ats_breakdown, dict):
            processed_resume["ats_score"] = ats_breakdown["total_score"]
            processed_resume["ats_breakdown"] = ats_breakdown
        return ats_breakdown
