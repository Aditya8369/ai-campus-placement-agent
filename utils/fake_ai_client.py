"""
Fake AI Client for Offline E2E Smoke Testing
============================================
Returns deterministic, schema-complete fixed responses without requiring any
API key or external network access. Supports simulated failure modes so tests
can verify that broken analysis or report steps are caught.
"""

import json
from typing import Any, Dict, Optional


FIXED_PLACEMENT_ANALYSIS: Dict[str, Any] = {
    "resume_analysis": {
        "ats_score": 81,
        "summary": "Fictional candidate with solid Python, Flask, PostgreSQL, and Docker experience.",
        "strengths": [
            "Quantified backend API latency improvement (28%)",
            "Clear single-column structure with Education, Skills, Experience, and Projects",
        ],
        "weaknesses": [
            "Missing Kubernetes orchestration experience for cloud-native roles",
        ],
        "grammar_suggestions": ["Use consistent past tense across completed internships."],
        "formatting_suggestions": ["Keep bullet points to one or two lines."],
        "project_feedback": "Good end-to-end backend project with clear metrics.",
        "experience_feedback": "Strong action verbs and measurable engineering impact.",
        "missing_skills": ["Kubernetes"],
        "overall_recommendation": "Highlight Docker and PostgreSQL scaling work and build a small Kubernetes deployment.",
    },
    "job_match": {
        "match_percentage": 80,
        "matched_skills": ["Python", "Flask", "PostgreSQL", "Docker", "Git"],
        "missing_skills": ["Kubernetes"],
        "required_certifications": [],
        "recommended_improvements": ["Add Kubernetes deployment manifest example to projects."],
        "top_5_resume_changes": [
            "Add Kubernetes basics to skills after completing a lab",
            "Emphasize PostgreSQL query optimization in summary",
        ],
    },
    "skill_gap": [
        {
            "skill": "Kubernetes",
            "importance": "Medium",
            "difficulty": "Medium",
            "learning_time": "2 weeks",
            "learning_resource": "Kubernetes Official Basics Tutorial",
            "project_suggestion": "Deploy a Flask + PostgreSQL app to a local cluster.",
            "priority": "Medium",
        }
    ],
    "learning_roadmap": [
        {
            "week": f"Week {i}",
            "topics": ["Container orchestration" if i == 1 else f"Backend reinforcement topic {i}"],
            "coding_practice": ["Array & HashMap drills"],
            "mini_projects": ["Containerize sample API"],
            "interview_questions": ["Explain REST API idempotency."],
            "revision_tasks": ["Review SQL indexing"],
            "estimated_hours": 10,
        }
        for i in range(1, 7)
    ],
}


class FakeAIClient:
    """Deterministic fake AI client returning fixed responses offline."""

    def __init__(self, break_mode: Optional[str] = None):
        self.break_mode = break_mode
        self.calls = 0

    def generate_json(self, system_instruction: str = "", prompt: str = "", **kwargs) -> Dict[str, Any]:
        self.calls += 1
        if self.break_mode == "malformed_json":
            raise ValueError("Simulated malformed AI JSON response")

        payload = json.loads(json.dumps(FIXED_PLACEMENT_ANALYSIS))
        if self.break_mode == "missing_section":
            payload.pop("learning_roadmap", None)
            payload.pop("skill_gap", None)
        return payload

    def run_analysis(
        self,
        resume_text: str,
        company_name: str = "Northstar Labs",
        job_description: str = "",
    ) -> Dict[str, Any]:
        if not resume_text or not resume_text.strip():
            raise ValueError("Resume text cannot be empty.")
        return self.generate_json(prompt=resume_text)
