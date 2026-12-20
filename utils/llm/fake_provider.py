"""
Deterministic Offline Fake LLM Provider (#983).

Designed for unit tests, CI pipelines, and offline local development (`LLM_PROVIDER=fake`)
without requiring network connectivity or paid API keys.
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, Iterable, List, Optional, Union

from utils.llm.base import (
    LLMProvider,
    LLMRequest,
    LLMResponse,
    TokenUsage,
    is_truncated_finish_reason,
    normalize_finish_reason,
)

FakeResponder = Callable[[LLMRequest], Union[str, Dict[str, Any], List[Any], LLMResponse]]


def _default_json_for_request(request: LLMRequest) -> Dict[str, Any]:
    """Synthesizes schema-appropriate deterministic JSON based on feature & prompt hints."""
    prompt_lower = f"{request.system_instruction}\n{request.prompt}".lower()
    feature = (request.feature or "").lower()

    if "bullet" in prompt_lower or "rewrites" in prompt_lower:
        return {
            "rewrites": [
                {
                    "flavor_id": "metric",
                    "rewritten_bullet": "Engineered Python backend services supporting reliable campus API workflows.",
                    "impact_score_boost": 22,
                    "explanation": "Highlights measurable engineering ownership.",
                },
                {
                    "flavor_id": "technical",
                    "rewritten_bullet": "Designed modular REST endpoints using Flask and SQL with automated test coverage.",
                    "impact_score_boost": 20,
                    "explanation": "Emphasizes backend architecture and testing.",
                },
                {
                    "flavor_id": "leadership",
                    "rewritten_bullet": "Coordinated feature implementation and code reviews for core application modules.",
                    "impact_score_boost": 18,
                    "explanation": "Highlights collaboration and technical leadership.",
                },
            ]
        }

    if "cover_letter" in prompt_lower or "outreach" in feature or "cold_email" in prompt_lower:
        return {
            "cover_letter": (
                "Dear Hiring Team,\n\n"
                "I am excited to apply for the Software Engineering role. My background in Python, Flask, "
                "and SQL aligns directly with your engineering team's needs.\n\n"
                "Thank you for your time and consideration.\n"
                "Sincerely,\nCandidate"
            ),
            "cold_email_subject": "Application for Software Engineering Role",
            "cold_email_body": "Hello Hiring Manager, I would welcome the opportunity to discuss my backend engineering projects.",
            "linkedin_dm": "Hi! I recently applied for the Software Engineering role and would love to connect.",
        }

    if "clarity_score" in prompt_lower or "red_flags_detected" in prompt_lower:
        return {
            "clarity_score": 82,
            "clarity_feedback": "Clear structure and direct explanation of technical decisions.",
            "length_assessment": "Optimal",
            "length_feedback": "Well-paced answer length for an HR interview response.",
            "red_flags_detected": [],
            "strengths": ["Structured delivery", "Concrete example referenced"],
            "suggestions": ["Add one brief sentence summarizing what you learned."],
        }

    if "confidence_score" in prompt_lower or feature == "interview":
        return {
            "confidence_score": 84,
            "communication_score": 85,
            "technical_accuracy": 86,
            "verbal_clarity_score": 85,
            "filler_words_detected": [],
            "filler_word_count": 0,
            "star_method_analysis": {
                "used_star": True,
                "feedback": "Good Situation-Action-Result flow in response.",
            },
            "suggestions": ["Include concrete trade-offs when discussing architecture."],
            "feedback": "Solid technical explanation with clear structure.",
        }

    if "situation" in prompt_lower and "task" in prompt_lower and "action" in prompt_lower and "result" in prompt_lower:
        return {
            "situation_score": 85,
            "task_score": 82,
            "action_score": 88,
            "result_score": 84,
            "overall_score": 85,
            "feedback": "Well-structured STAR story with clear personal ownership.",
            "improvements": ["Quantify final impact if verified metrics are available."],
        }

    return {
        "resume_analysis": {
            "ats_score": 80,
            "summary": "Candidate shows solid software engineering fundamentals.",
            "strengths": ["Python", "SQL", "Problem Solving"],
            "weaknesses": ["Cloud Infrastructure"],
            "grammar_suggestions": ["Keep bullet tense consistent across entries."],
            "formatting_suggestions": ["Maintain consistent spacing between sections."],
            "project_feedback": "Projects demonstrate practical application development skills.",
            "experience_feedback": "Experience entries clearly state technical contributions.",
            "missing_skills": ["Docker", "Kubernetes"],
            "overall_recommendation": "Highlight backend projects and reinforce deployment tooling.",
        },
        "job_match": {
            "match_percentage": 76,
            "matched_skills": ["Python", "SQL"],
            "missing_skills": ["Docker"],
            "required_certifications": [],
            "recommended_improvements": ["Containerize an existing Flask service."],
            "top_5_resume_changes": [
                "Lead with strongest software engineering project.",
                "Align technical skills section with role requirements.",
                "Highlight testing practices.",
                "Clarify database design experience.",
                "Link public code repositories.",
            ],
        },
        "skill_gap": [
            {
                "skill": "Docker",
                "importance": "High",
                "difficulty": "Medium",
                "learning_time": "2 weeks",
                "learning_resource": "Official Docker Docs",
                "project_suggestion": "Containerize a Flask API with multi-stage builds.",
                "priority": "High",
            }
        ],
        "learning_roadmap": [
            {
                "week": f"Week {w}",
                "topics": ["Core Systems & Coding Practice"],
                "coding_practice": ["Two Sum", "Valid Parentheses"],
                "mini_projects": ["REST Service Module"],
                "interview_questions": ["Explain indexing trade-offs in SQL."],
                "revision_tasks": ["Review algorithm complexities."],
                "estimated_hours": 10,
            }
            for w in range(1, 7)
        ],
        "interview_questions": {
            "hr": ["Tell me about yourself."],
            "technical": ["Explain RESTful status codes and idempotency."],
            "behavioral": ["Describe a challenging technical bug you resolved."],
        },
        "overall_recommendation_summary": "Solid engineering readiness with targeted practice in deployment tooling.",
    }


class FakeLLMProvider(LLMProvider):
    """
    Offline deterministic provider for testing and network-free local development.

    Accepts either:
    - a queue/list of responses/exceptions (`responses=[...]`) consumed FIFO,
    - a single canned string/dict (`default_response=...`),
    - a callable `responder(request)`, or
    - automatic placement-domain defaults when nothing is supplied.
    """

    provider_name = "fake"

    def __init__(
        self,
        responses: Optional[Iterable[Any]] = None,
        default_response: Any = None,
        responder: Optional[FakeResponder] = None,
        model: Optional[str] = None,
    ):
        self._queue: List[Any] = list(responses) if responses is not None else []
        self._default_response = default_response
        self._responder = responder
        self._explicit_model = model
        self.calls: List[Dict[str, Any]] = []

    @property
    def default_model(self) -> str:
        return self._explicit_model or os.getenv("LLM_MODEL", "fake-llm-v1")

    def enqueue(self, *items: Any) -> None:
        """Append canned responses or exceptions for subsequent calls."""
        self._queue.extend(items)

    def clear_calls(self) -> None:
        """Reset recorded call history."""
        self.calls.clear()

    def _next_item(self, request: LLMRequest, *, json_mode: bool) -> LLMResponse:
        self.calls.append(
            {
                "mode": "json" if json_mode else "text",
                "prompt": request.prompt,
                "system_instruction": request.system_instruction,
                "schema_hint": request.schema_hint,
                "temperature": request.temperature,
                "top_p": request.top_p,
                "timeout": request.timeout,
                "model": request.model or self.default_model,
                "feature": request.feature,
            }
        )

        item: Any = None
        if self._queue:
            item = self._queue.pop(0)
        elif self._responder is not None:
            item = self._responder(request)
        elif self._default_response is not None:
            item = self._default_response
        else:
            configured_stub = os.getenv("AI_STUB_RESPONSE") or os.getenv("FAKE_LLM_RESPONSE")
            if not configured_stub:
                try:
                    from flask import current_app, has_app_context

                    if has_app_context():
                        configured_stub = current_app.config.get("AI_STUB_RESPONSE")
                except Exception:
                    configured_stub = None
            if not configured_stub:
                try:
                    import config

                    configured_stub = getattr(config, "AI_STUB_RESPONSE", "")
                except Exception:
                    configured_stub = ""

            if configured_stub:
                item = configured_stub
            else:
                item = (
                    _default_json_for_request(request)
                    if json_mode
                    else "Deterministic fake LLM response."
                )

        if isinstance(item, type) and issubclass(item, Exception):
            raise item()
        if isinstance(item, Exception):
            raise item
        if isinstance(item, LLMResponse):
            if not item.finish_reason:
                item.finish_reason = "STOP"
            if is_truncated_finish_reason(item.finish_reason):
                item.truncated = True
            return item

        text = json.dumps(item) if isinstance(item, (dict, list)) else str(item)
        prompt_tokens = max(1, len(request.prompt or "") // 4)
        completion_tokens = max(1, len(text) // 4)
        return LLMResponse(
            text=text,
            usage=TokenUsage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
            model=request.model or self.default_model,
            provider=self.provider_name,
            raw_response=item,
            finish_reason="STOP",
            truncated=False,
        )

    def generate_text(self, request: LLMRequest) -> LLMResponse:
        return self._next_item(request, json_mode=False)

    def generate_json(self, request: LLMRequest) -> LLMResponse:
        return self._next_item(request, json_mode=True)

    def health_check(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        return {
            "provider": "Fake LLM Provider",
            "model": self.default_model,
            "configured": True,
            "status": "operational",
            "mode": "fake",
            "message": "Offline deterministic Fake LLM provider active.",
        }
