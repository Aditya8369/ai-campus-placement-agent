import copy
import logging
from typing import Any, Dict, List, Optional, Tuple

try:
    from pydantic import BaseModel, Field, ValidationError, field_validator

    _HAS_PYDANTIC = True
except ImportError:  # pragma: no cover - fallback when pydantic is absent
    _HAS_PYDANTIC = False
    ValidationError = ValueError

    class BaseModel:  # type: ignore[no-redef]
        """Minimal fallback BaseModel shim when pydantic is unavailable."""

        def __init__(self, **data: Any) -> None:
            for key, value in data.items():
                setattr(self, key, value)

        @classmethod
        def model_validate(cls, data: Any) -> "BaseModel":
            if not isinstance(data, dict):
                raise ValueError(f"Expected dict, got {type(data)}")
            return cls(**data)

        def model_dump(self) -> Dict[str, Any]:
            return dict(self.__dict__)

    def Field(default: Any = None, default_factory: Any = None, **kwargs: Any) -> Any:  # type: ignore[misc]
        return default_factory() if default_factory is not None else default

    def field_validator(*fields: str, **kwargs: Any):  # type: ignore[misc]
        def _decorator(fn: Any) -> Any:
            return fn

        return _decorator


logger = logging.getLogger(__name__)

# Default fallbacks for each section when missing or invalid
DEFAULT_RESUME_ANALYSIS: Dict[str, Any] = {
    "ats_score": 0,
    "summary": "Resume summary details are currently unavailable.",
    "strengths": [],
    "weaknesses": [],
    "grammar_suggestions": [],
    "formatting_suggestions": [],
    "project_feedback": "Detailed project feedback is currently unavailable.",
    "experience_feedback": "Detailed professional experience feedback is currently unavailable.",
    "missing_skills": [],
    "overall_recommendation": "Resume recommendations are currently unavailable.",
    "status": "unavailable",
}

DEFAULT_JOB_MATCH: Dict[str, Any] = {
    "match_percentage": 0,
    "matched_skills": [],
    "missing_skills": [],
    "required_certifications": [],
    "recommended_improvements": ["Job match analysis is currently unavailable."],
    "top_5_resume_changes": [
        "Tailor the resume header and summary to highlight relevant keywords.",
        "Explicitly list all matched technical skills in the skills section.",
        "Detail past projects that utilize the missing skills identified.",
        "Incorporate action verbs when describing role responsibilities.",
        "Showcase certifications that demonstrate expertise in core areas.",
    ],
    "status": "unavailable",
}

DEFAULT_SKILL_GAP: List[Dict[str, Any]] = []

DEFAULT_ROADMAP: List[Dict[str, Any]] = []

DEFAULT_INTERVIEW_QUESTIONS: Dict[str, List[str]] = {
    "hr": [
        "Tell me about yourself and walk me through your resume.",
        "Why are you interested in joining our company specifically?",
        "What are your core strengths and areas of improvement?",
        "Where do you see yourself five years from now?",
        "How do you prioritize tasks when working under tight deadlines?",
    ],
    "technical": [
        "What are the differences between SQL and NoSQL databases?",
        "Explain the concept and practical benefits of polymorphism in OOP.",
        "How do you analyze and optimize the complexity of a slow algorithm?",
        "What is the difference between TCP and UDP protocols?",
        "How does virtual memory work in modern operating systems?",
    ],
    "behavioral": [
        "Tell me about a challenging team project where a conflict arose and how you handled it.",
        "Describe a time you had to learn a complex new skill or framework in a very short time.",
        "Share an example of a mistake or failure in your academic/professional life and what you learned.",
        "Describe a situation where you went above and beyond to deliver a project on time.",
        "How do you handle receiving critical feedback from team members or mentors?",
    ],
}

DEFAULT_OVERALL_SUMMARY = "Overall campus placement analysis successfully compiled."


def _parse_bounded_int(value: Any, *, field_name: str, minimum: int, maximum: int, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool):
        raise ValueError(f"Invalid {field_name}: boolean {value!r} is not allowed")
    try:
        parsed = int(round(float(value)))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    return max(minimum, min(maximum, parsed))


def _parse_str_list(value: Any, *, field_name: str = "list") -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        cleaned: List[str] = []
        for item in value:
            if item is None:
                continue
            if isinstance(item, (dict, list, bool)):
                raise ValueError(f"Invalid item type {type(item).__name__} in {field_name}")
            text = str(item).strip()
            if text:
                cleaned.append(text)
        return cleaned
    if isinstance(value, str):
        clean = value.strip()
        return [clean] if clean else []
    raise ValueError(f"Expected list or string for {field_name}, got {type(value).__name__}")


def _parse_str_field(value: Any, *, field_name: str = "string") -> str:
    if value is None:
        return ""
    if isinstance(value, bool) or isinstance(value, (list, dict)):
        raise ValueError(f"Expected string for {field_name}, got {type(value).__name__}")
    if isinstance(value, (str, int, float)):
        return str(value).strip()
    raise ValueError(f"Expected string for {field_name}, got {type(value).__name__}")


class ResumeAnalysisSchema(BaseModel):
    ats_score: int = Field(default=0, ge=0, le=100)
    summary: str = Field(default="Resume summary details are currently unavailable.")
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    grammar_suggestions: List[str] = Field(default_factory=list)
    formatting_suggestions: List[str] = Field(default_factory=list)
    project_feedback: str = Field(default="Detailed project feedback is unavailable.")
    experience_feedback: str = Field(default="Detailed professional experience feedback is unavailable.")
    missing_skills: List[str] = Field(default_factory=list)
    overall_recommendation: str = Field(default="Consider tailoring experience bullet points to matches.")

    @field_validator("ats_score", mode="before")
    @classmethod
    def parse_ats_score(cls, v: Any) -> int:
        return _parse_bounded_int(v, field_name="ATS score", minimum=0, maximum=100, default=0)

    @field_validator(
        "strengths",
        "weaknesses",
        "grammar_suggestions",
        "formatting_suggestions",
        "missing_skills",
        mode="before",
    )
    @classmethod
    def parse_str_list(cls, v: Any) -> List[str]:
        return _parse_str_list(v, field_name="resume_analysis list")

    @field_validator("summary", "project_feedback", "experience_feedback", "overall_recommendation", mode="before")
    @classmethod
    def parse_str_fields(cls, v: Any) -> str:
        return _parse_str_field(v, field_name="resume_analysis text")


class JobMatchSchema(BaseModel):
    match_percentage: int = Field(default=0, ge=0, le=100)
    matched_skills: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    required_certifications: List[str] = Field(default_factory=list)
    recommended_improvements: List[str] = Field(default_factory=list)
    top_5_resume_changes: List[str] = Field(default_factory=list)

    @field_validator("match_percentage", mode="before")
    @classmethod
    def parse_match_percentage(cls, v: Any) -> int:
        return _parse_bounded_int(v, field_name="match percentage", minimum=0, maximum=100, default=0)

    @field_validator(
        "matched_skills",
        "missing_skills",
        "required_certifications",
        "recommended_improvements",
        "top_5_resume_changes",
        mode="before",
    )
    @classmethod
    def parse_job_str_list(cls, v: Any) -> List[str]:
        return _parse_str_list(v, field_name="job_match list")


class SkillGapItemSchema(BaseModel):
    skill: str = Field(default="General Technical Concepts")
    importance: str = Field(default="Medium")
    difficulty: str = Field(default="Medium")
    learning_time: str = Field(default="2 weeks")
    learning_resource: str = Field(default="Coursera / Udemy / Official Documentation")
    project_suggestion: str = Field(default="Design a custom proof-of-concept project incorporating this skill.")
    priority: str = Field(default="Medium")

    @field_validator("importance", "priority", mode="before")
    @classmethod
    def validate_importance_priority(cls, v: Any) -> str:
        if v is None or v == "":
            return "Medium"
        if isinstance(v, (bool, list, dict)):
            raise ValueError(f"Invalid importance/priority type: {type(v).__name__}")
        v_str = str(v).strip().capitalize()
        return v_str if v_str in ("High", "Medium", "Low") else "Medium"

    @field_validator("difficulty", mode="before")
    @classmethod
    def validate_difficulty(cls, v: Any) -> str:
        if v is None or v == "":
            return "Medium"
        if isinstance(v, (bool, list, dict)):
            raise ValueError(f"Invalid difficulty type: {type(v).__name__}")
        v_str = str(v).strip().capitalize()
        return v_str if v_str in ("Easy", "Medium", "Hard") else "Medium"

    @field_validator("skill", mode="before")
    @classmethod
    def validate_skill_name(cls, v: Any) -> str:
        clean = _parse_str_field(v, field_name="skill")
        if not clean:
            raise ValueError("Skill gap item must contain a non-empty 'skill' name")
        return clean

    @field_validator("learning_time", "learning_resource", "project_suggestion", mode="before")
    @classmethod
    def sanitize_str(cls, v: Any) -> str:
        return _parse_str_field(v, field_name="skill_gap text")


class RoadmapWeekSchema(BaseModel):
    week: str = Field(default="Week 1")
    topics: List[str] = Field(default_factory=list)
    coding_practice: List[str] = Field(default_factory=list)
    mini_projects: List[str] = Field(default_factory=list)
    interview_questions: List[str] = Field(default_factory=list)
    revision_tasks: List[str] = Field(default_factory=list)
    estimated_hours: int = Field(default=10, ge=1, le=80)

    @field_validator("week", mode="before")
    @classmethod
    def parse_week_label(cls, v: Any) -> str:
        clean = _parse_str_field(v, field_name="week")
        return clean or "Week 1"

    @field_validator("estimated_hours", mode="before")
    @classmethod
    def parse_hours(cls, v: Any) -> int:
        return _parse_bounded_int(v, field_name="estimated hours", minimum=1, maximum=80, default=10)

    @field_validator("topics", "coding_practice", "mini_projects", "interview_questions", "revision_tasks", mode="before")
    @classmethod
    def parse_roadmap_lists(cls, v: Any) -> List[str]:
        return _parse_str_list(v, field_name="roadmap list")


class InterviewQuestionsSchema(BaseModel):
    hr: List[str] = Field(default_factory=list)
    technical: List[str] = Field(default_factory=list)
    behavioral: List[str] = Field(default_factory=list)

    @field_validator("hr", "technical", "behavioral", mode="before")
    @classmethod
    def parse_q_list(cls, v: Any) -> List[str]:
        return _parse_str_list(v, field_name="interview_questions list")


class OverallRecommendationSummarySchema(BaseModel):
    summary: str = Field(default=DEFAULT_OVERALL_SUMMARY)

    @field_validator("summary", mode="before")
    @classmethod
    def parse_summary_text(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError("overall_recommendation_summary must be a non-empty string")
        return v.strip()


class CoordinatorResponseSchema(BaseModel):
    resume_analysis: Optional[ResumeAnalysisSchema] = None
    job_match: Optional[JobMatchSchema] = None
    skill_gap: Optional[List[SkillGapItemSchema]] = None
    learning_roadmap: Optional[List[RoadmapWeekSchema]] = None
    interview_questions: Optional[InterviewQuestionsSchema] = None
    overall_recommendation_summary: Optional[str] = None


# Explicit JSON Schema specifications defining every agent block (works both with and without Pydantic)
AGENT_BLOCK_JSON_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "resume_analysis": {
        "type": "object",
        "required": ["ats_score"],
        "properties": {
            "ats_score": {"type": "integer", "minimum": 0, "maximum": 100},
            "summary": {"type": "string"},
            "strengths": {"type": "array", "items": {"type": "string"}},
            "weaknesses": {"type": "array", "items": {"type": "string"}},
            "grammar_suggestions": {"type": "array", "items": {"type": "string"}},
            "formatting_suggestions": {"type": "array", "items": {"type": "string"}},
            "project_feedback": {"type": "string"},
            "experience_feedback": {"type": "string"},
            "missing_skills": {"type": "array", "items": {"type": "string"}},
            "overall_recommendation": {"type": "string"},
        },
    },
    "job_match": {
        "type": "object",
        "required": ["match_percentage"],
        "properties": {
            "match_percentage": {"type": "integer", "minimum": 0, "maximum": 100},
            "matched_skills": {"type": "array", "items": {"type": "string"}},
            "missing_skills": {"type": "array", "items": {"type": "string"}},
            "required_certifications": {"type": "array", "items": {"type": "string"}},
            "recommended_improvements": {"type": "array", "items": {"type": "string"}},
            "top_5_resume_changes": {"type": "array", "items": {"type": "string"}},
        },
    },
    "skill_gap": {
        "type": "array",
        "minItems": 1,
        "items": {
            "type": "object",
            "required": ["skill"],
            "properties": {
                "skill": {"type": "string", "minLength": 1},
                "importance": {"type": "string", "enum": ["High", "Medium", "Low"]},
                "difficulty": {"type": "string", "enum": ["Easy", "Medium", "Hard"]},
                "learning_time": {"type": "string"},
                "learning_resource": {"type": "string"},
                "project_suggestion": {"type": "string"},
                "priority": {"type": "string", "enum": ["High", "Medium", "Low"]},
            },
        },
    },
    "learning_roadmap": {
        "type": "array",
        "minItems": 1,
        "items": {
            "type": "object",
            "properties": {
                "week": {"type": "string"},
                "topics": {"type": "array", "items": {"type": "string"}},
                "coding_practice": {"type": "array", "items": {"type": "string"}},
                "mini_projects": {"type": "array", "items": {"type": "string"}},
                "interview_questions": {"type": "array", "items": {"type": "string"}},
                "revision_tasks": {"type": "array", "items": {"type": "string"}},
                "estimated_hours": {"type": "integer", "minimum": 1, "maximum": 80},
            },
        },
    },
    "interview_questions": {
        "type": "object",
        "properties": {
            "hr": {"type": "array", "items": {"type": "string"}},
            "technical": {"type": "array", "items": {"type": "string"}},
            "behavioral": {"type": "array", "items": {"type": "string"}},
        },
    },
    "overall_recommendation_summary": {
        "type": "string",
        "minLength": 1,
    },
}


COORDINATOR_RESPONSE_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": copy.deepcopy(AGENT_BLOCK_JSON_SCHEMAS),
    "required": [
        "resume_analysis",
        "job_match",
        "skill_gap",
        "learning_roadmap",
        "interview_questions",
        "overall_recommendation_summary",
    ],
}


def get_agent_block_schemas() -> Dict[str, Dict[str, Any]]:
    """Return JSON Schema definitions for each coordinator agent block."""
    schemas = copy.deepcopy(AGENT_BLOCK_JSON_SCHEMAS)
    if _HAS_PYDANTIC:
        schemas["resume_analysis_pydantic"] = ResumeAnalysisSchema.model_json_schema()
        schemas["job_match_pydantic"] = JobMatchSchema.model_json_schema()
        schemas["skill_gap_item_pydantic"] = SkillGapItemSchema.model_json_schema()
        schemas["learning_roadmap_week_pydantic"] = RoadmapWeekSchema.model_json_schema()
        schemas["interview_questions_pydantic"] = InterviewQuestionsSchema.model_json_schema()
        schemas["overall_recommendation_summary_pydantic"] = (
            OverallRecommendationSummarySchema.model_json_schema()
        )
    return schemas


def get_coordinator_response_schema() -> Dict[str, Any]:
    """Return the unified root JSON Schema for CoordinatorAgent structured output."""
    return copy.deepcopy(COORDINATOR_RESPONSE_JSON_SCHEMA)


def _validate_resume_block_manual(raw_resume: Dict[str, Any]) -> Dict[str, Any]:
    summary_present = "summary" in raw_resume and raw_resume.get("summary") is not None
    summary = (
        _parse_str_field(raw_resume.get("summary"), field_name="summary")
        if summary_present
        else DEFAULT_RESUME_ANALYSIS["summary"]
    )
    project_feedback = (
        _parse_str_field(raw_resume.get("project_feedback"), field_name="project_feedback")
        if "project_feedback" in raw_resume and raw_resume.get("project_feedback") is not None
        else "Detailed project feedback is unavailable."
    )
    experience_feedback = (
        _parse_str_field(raw_resume.get("experience_feedback"), field_name="experience_feedback")
        if "experience_feedback" in raw_resume and raw_resume.get("experience_feedback") is not None
        else "Detailed professional experience feedback is unavailable."
    )
    overall_recommendation = (
        _parse_str_field(raw_resume.get("overall_recommendation"), field_name="overall_recommendation")
        if "overall_recommendation" in raw_resume and raw_resume.get("overall_recommendation") is not None
        else "Consider tailoring experience bullet points to matches."
    )
    return {
        "ats_score": _parse_bounded_int(raw_resume.get("ats_score"), field_name="ATS score", minimum=0, maximum=100, default=0),
        "summary": summary,
        "strengths": _parse_str_list(raw_resume.get("strengths"), field_name="strengths"),
        "weaknesses": _parse_str_list(raw_resume.get("weaknesses"), field_name="weaknesses"),
        "grammar_suggestions": _parse_str_list(raw_resume.get("grammar_suggestions"), field_name="grammar_suggestions"),
        "formatting_suggestions": _parse_str_list(raw_resume.get("formatting_suggestions"), field_name="formatting_suggestions"),
        "project_feedback": project_feedback,
        "experience_feedback": experience_feedback,
        "missing_skills": _parse_str_list(raw_resume.get("missing_skills"), field_name="missing_skills"),
        "overall_recommendation": overall_recommendation,
    }


def _validate_job_match_manual(raw_job: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "match_percentage": _parse_bounded_int(raw_job.get("match_percentage"), field_name="match_percentage", minimum=0, maximum=100, default=0),
        "matched_skills": _parse_str_list(raw_job.get("matched_skills"), field_name="matched_skills"),
        "missing_skills": _parse_str_list(raw_job.get("missing_skills"), field_name="missing_skills"),
        "required_certifications": _parse_str_list(raw_job.get("required_certifications"), field_name="required_certifications"),
        "recommended_improvements": _parse_str_list(raw_job.get("recommended_improvements"), field_name="recommended_improvements"),
        "top_5_resume_changes": _parse_str_list(raw_job.get("top_5_resume_changes"), field_name="top_5_resume_changes"),
    }


def _validate_skill_gap_item_manual(item: Dict[str, Any]) -> Dict[str, Any]:
    if "skill" not in item:
        raise ValueError("Missing required key 'skill'")
    skill = SkillGapItemSchema.validate_skill_name(item.get("skill"))
    return {
        "skill": skill,
        "importance": SkillGapItemSchema.validate_importance_priority(item.get("importance")),
        "difficulty": SkillGapItemSchema.validate_difficulty(item.get("difficulty")),
        "learning_time": _parse_str_field(item.get("learning_time", "2 weeks"), field_name="learning_time") or "2 weeks",
        "learning_resource": _parse_str_field(
            item.get("learning_resource", "Coursera / Udemy / Official Documentation"),
            field_name="learning_resource",
        )
        or "Coursera / Udemy / Official Documentation",
        "project_suggestion": _parse_str_field(
            item.get("project_suggestion", "Design a custom proof-of-concept project incorporating this skill."),
            field_name="project_suggestion",
        )
        or "Design a custom proof-of-concept project incorporating this skill.",
        "priority": SkillGapItemSchema.validate_importance_priority(item.get("priority")),
    }


def _validate_roadmap_week_manual(week_item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "week": (_parse_str_field(week_item.get("week"), field_name="week") or "Week 1")
        if week_item.get("week") is not None
        else "Week 1",
        "topics": _parse_str_list(week_item.get("topics"), field_name="topics"),
        "coding_practice": _parse_str_list(week_item.get("coding_practice"), field_name="coding_practice"),
        "mini_projects": _parse_str_list(week_item.get("mini_projects"), field_name="mini_projects"),
        "interview_questions": _parse_str_list(week_item.get("interview_questions"), field_name="interview_questions"),
        "revision_tasks": _parse_str_list(week_item.get("revision_tasks"), field_name="revision_tasks"),
        "estimated_hours": _parse_bounded_int(week_item.get("estimated_hours"), field_name="estimated_hours", minimum=1, maximum=80, default=10),
    }


def _validate_interview_questions_manual(raw_interview: Dict[str, Any]) -> Dict[str, List[str]]:
    return {
        "hr": _parse_str_list(raw_interview.get("hr"), field_name="hr"),
        "technical": _parse_str_list(raw_interview.get("technical"), field_name="technical"),
        "behavioral": _parse_str_list(raw_interview.get("behavioral"), field_name="behavioral"),
    }


def validate_agent_block(section_name: str, block_data: Any) -> Tuple[bool, Any, Optional[str]]:
    """
    Validate a single coordinator agent block against its Pydantic/JSON schema.
    Returns (is_valid, sanitized_or_fallback_block, error_reason_or_None).
    """
    if section_name == "resume_analysis":
        if not isinstance(block_data, dict) or not block_data:
            return False, copy.deepcopy(DEFAULT_RESUME_ANALYSIS), "Missing or empty resume_analysis object."
        try:
            data_dict = (
                ResumeAnalysisSchema.model_validate(block_data).model_dump()
                if _HAS_PYDANTIC
                else _validate_resume_block_manual(block_data)
            )
        except (ValidationError, ValueError) as err:
            return False, copy.deepcopy(DEFAULT_RESUME_ANALYSIS), str(err)

        has_lists = any(
            data_dict.get(k)
            for k in ("strengths", "weaknesses", "grammar_suggestions", "formatting_suggestions", "missing_skills")
        )
        has_summary = bool(str(data_dict.get("summary") or "").strip())
        if not has_lists and not has_summary:
            return (
                False,
                copy.deepcopy(DEFAULT_RESUME_ANALYSIS),
                "resume_analysis contained empty summary and empty feedback lists.",
            )
        data_dict["status"] = "available"
        return True, data_dict, None

    if section_name == "job_match":
        if not isinstance(block_data, dict) or not block_data:
            return False, copy.deepcopy(DEFAULT_JOB_MATCH), "Missing or empty job_match object."
        try:
            data_dict = (
                JobMatchSchema.model_validate(block_data).model_dump()
                if _HAS_PYDANTIC
                else _validate_job_match_manual(block_data)
            )
        except (ValidationError, ValueError) as err:
            return False, copy.deepcopy(DEFAULT_JOB_MATCH), str(err)

        has_any_items = any(
            data_dict.get(k)
            for k in (
                "matched_skills",
                "missing_skills",
                "required_certifications",
                "recommended_improvements",
                "top_5_resume_changes",
            )
        )
        if not has_any_items:
            return (
                False,
                copy.deepcopy(DEFAULT_JOB_MATCH),
                "job_match contained only empty arrays without skill or improvement details.",
            )
        data_dict["status"] = "available"
        return True, data_dict, None

    if section_name == "skill_gap":
        if not isinstance(block_data, list) or len(block_data) == 0:
            return False, list(DEFAULT_SKILL_GAP), "Missing or empty skill_gap array."
        valid_items: List[Dict[str, Any]] = []
        for idx, item in enumerate(block_data):
            if not isinstance(item, dict) or not item:
                logger.warning("CoordinatorSchema: skill_gap item %d is not a non-empty dict.", idx)
                continue
            try:
                if _HAS_PYDANTIC:
                    if "skill" not in item:
                        raise ValueError("Missing required key 'skill'")
                    valid_items.append(SkillGapItemSchema.model_validate(item).model_dump())
                else:
                    valid_items.append(_validate_skill_gap_item_manual(item))
            except (ValidationError, ValueError) as err:
                logger.warning("CoordinatorSchema: skill_gap item %d invalid (%s).", idx, err)
        if not valid_items:
            return False, list(DEFAULT_SKILL_GAP), "skill_gap contained no valid skill gap items."
        return True, valid_items, None

    if section_name == "learning_roadmap":
        if not isinstance(block_data, list) or len(block_data) == 0:
            return False, list(DEFAULT_ROADMAP), "Missing or empty learning_roadmap array."
        valid_weeks: List[Dict[str, Any]] = []
        for idx, week_item in enumerate(block_data):
            if not isinstance(week_item, dict) or not week_item:
                logger.warning("CoordinatorSchema: roadmap week %d is not a non-empty dict.", idx)
                continue
            try:
                week_dict = (
                    RoadmapWeekSchema.model_validate(week_item).model_dump()
                    if _HAS_PYDANTIC
                    else _validate_roadmap_week_manual(week_item)
                )
            except (ValidationError, ValueError) as err:
                logger.warning("CoordinatorSchema: roadmap week %d invalid (%s).", idx, err)
                continue
            has_week_content = any(
                week_dict.get(k)
                for k in ("topics", "coding_practice", "mini_projects", "interview_questions", "revision_tasks")
            )
            if not has_week_content:
                logger.warning("CoordinatorSchema: roadmap week %d has only empty task arrays.", idx)
                continue
            valid_weeks.append(week_dict)
        if not valid_weeks:
            return False, list(DEFAULT_ROADMAP), "learning_roadmap contained only empty or invalid weeks."
        return True, valid_weeks, None

    if section_name == "interview_questions":
        if not isinstance(block_data, dict) or not block_data:
            return False, copy.deepcopy(DEFAULT_INTERVIEW_QUESTIONS), "Missing or empty interview_questions object."
        try:
            q_dict = (
                InterviewQuestionsSchema.model_validate(block_data).model_dump()
                if _HAS_PYDANTIC
                else _validate_interview_questions_manual(block_data)
            )
        except (ValidationError, ValueError) as err:
            return False, copy.deepcopy(DEFAULT_INTERVIEW_QUESTIONS), str(err)

        total_questions = len(q_dict.get("hr", [])) + len(q_dict.get("technical", [])) + len(q_dict.get("behavioral", []))
        if total_questions == 0:
            return (
                False,
                copy.deepcopy(DEFAULT_INTERVIEW_QUESTIONS),
                "interview_questions contained only empty arrays.",
            )
        return True, q_dict, None

    if section_name == "overall_recommendation_summary":
        if isinstance(block_data, str) and block_data.strip():
            return True, block_data.strip(), None
        return (
            False,
            DEFAULT_OVERALL_SUMMARY,
            "overall_recommendation_summary missing, empty, or wrong type.",
        )

    raise ValueError(f"Unknown coordinator agent block: {section_name}")


def validate_coordinator_payload_with_errors(
    raw_data: Any,
) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, str]]:
    """
    Validate all sub-agent blocks and return (sanitized_blocks, section_status, section_errors).
    """
    section_names = (
        "resume_analysis",
        "job_match",
        "skill_gap",
        "learning_roadmap",
        "interview_questions",
        "overall_recommendation_summary",
    )
    section_status: Dict[str, str] = {name: "unavailable" for name in section_names}
    section_errors: Dict[str, str] = {}

    if not isinstance(raw_data, dict):
        logger.warning(
            "CoordinatorSchema: Root payload is not a dict (%s). All sections marked unavailable.",
            type(raw_data).__name__,
        )
        sanitized_payload = {
            "resume_analysis": copy.deepcopy(DEFAULT_RESUME_ANALYSIS),
            "job_match": copy.deepcopy(DEFAULT_JOB_MATCH),
            "skill_gap": list(DEFAULT_SKILL_GAP),
            "learning_roadmap": list(DEFAULT_ROADMAP),
            "interview_questions": copy.deepcopy(DEFAULT_INTERVIEW_QUESTIONS),
            "overall_recommendation_summary": DEFAULT_OVERALL_SUMMARY,
        }
        section_errors = {
            name: f"Root payload is {type(raw_data).__name__}, expected object."
            for name in section_names
        }
        return sanitized_payload, section_status, section_errors

    sanitized_payload: Dict[str, Any] = {}
    for section_name in section_names:
        is_valid, block_value, error_reason = validate_agent_block(section_name, raw_data.get(section_name))
        sanitized_payload[section_name] = block_value
        if is_valid:
            section_status[section_name] = "available"
        else:
            section_status[section_name] = "unavailable"
            if error_reason:
                section_errors[section_name] = error_reason
                logger.info("CoordinatorSchema: %s degraded (%s).", section_name, error_reason)

    return sanitized_payload, section_status, section_errors


def validate_coordinator_payload(raw_data: Any) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """
    Validates the raw LLM response using Pydantic/JSON schemas for each sub-agent's block.
    If a section is missing, malformed, has empty arrays, or has wrong types:
    - Safe default values are filled in.
    - The section status is marked as 'unavailable'.
    - Valid sections remain 'available' and render normally.

    Returns a tuple of (sanitized_blocks_dict, section_status_dict).
    """
    sanitized_payload, section_status, _ = validate_coordinator_payload_with_errors(raw_data)
    return sanitized_payload, section_status
