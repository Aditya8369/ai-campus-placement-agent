"""
Prompt Evaluation & Regression Runner
=====================================
Runs versioned prompts from `prompts.py` against fictional resume fixtures using
a deterministic fake provider in CI (no API key required) or an optional live
Gemini provider for manual evaluation runs.

Guarantees:
- No API key is needed in CI or unit tests.
- Breaking a prompt's output schema or JSON format causes validation to fail.
- Checks that every skill mentioned as matched in the output appears in the input resume.
- Verifies score bounds, required sections, and fixture privacy (no real PII).
"""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol, Tuple

import prompts

DEFAULT_FIXTURES_PATH = (
    Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "prompt_eval_resumes.json"
)

# Canonical skill vocabulary used by the deterministic fake provider and skill extraction
KNOWN_SKILLS = [
    "Python", "Java", "C++", "C#", "C", "JavaScript", "TypeScript", "Go", "Rust",
    "Dart", "Kotlin", "SQL", "HTML", "CSS", "React", "Node.js", "Express.js",
    "Flask", "Django", "FastAPI", "Spring Boot", "Tailwind CSS", "Flutter",
    "PostgreSQL", "MySQL", "MongoDB", "SQLite", "Redis", "Docker", "Kubernetes",
    "Terraform", "AWS", "Linux", "Git", "GitHub Actions", "CI/CD", "REST APIs",
    "Kafka", "PyTorch", "Scikit-Learn", "Pandas", "NumPy", "PyTest", "Selenium",
    "Postman", "Unit Testing", "Operating Systems", "Computer Networks",
    "Data Structures", "Algorithms", "Data Visualization",
]

PROMPT_SPECS: Dict[str, Dict[str, Any]] = {
    "analysis": {
        "system_attr": "ANALYSIS_SYSTEM_INSTRUCTION",
        "user_attr": "ANALYSIS_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["company_name", "company_details", "job_description", "resume_text"],
        "required_top_keys": ["resume_analysis", "job_match", "skill_gap", "learning_roadmap"],
        "expects_json": True,
    },
    "interview_eval": {
        "system_attr": "INTERVIEW_EVAL_SYSTEM_INSTRUCTION",
        "user_attr": "INTERVIEW_EVAL_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["candidate_answer", "question", "question_type"],
        "required_top_keys": ["confidence_score", "communication_score", "technical_accuracy", "feedback"],
        "expects_json": True,
    },
    "coding_problem": {
        "system_attr": "CODING_PROBLEM_SYSTEM_INSTRUCTION",
        "user_attr": "CODING_PROBLEM_PROMPT_TEMPLATE",
        "required_placeholders": ["category", "company_name", "difficulty"],
        "required_top_keys": ["title", "difficulty", "description", "examples", "constraints", "starter_code", "test_cases"],
        "expects_json": True,
    },
    "coding_eval": {
        "system_attr": "CODING_EVAL_SYSTEM_INSTRUCTION",
        "user_attr": "CODING_EVAL_PROMPT_TEMPLATE",
        "required_placeholders": ["candidate_code", "constraints", "language", "problem_description", "problem_title", "test_cases"],
        "required_top_keys": ["correctness_score", "code_quality_score", "all_passed", "time_complexity", "space_complexity", "feedback"],
        "expects_json": True,
    },
    "star": {
        "system_attr": "STAR_SYSTEM_INSTRUCTION",
        "user_attr": "STAR_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["answer", "question", "question_type", "speech_metrics_str"],
        "required_top_keys": ["star_score", "situation", "task", "action", "result", "coaching"],
        "expects_json": True,
    },
    "outreach": {
        "system_attr": "OUTREACH_SYSTEM_INSTRUCTION",
        "user_attr": "OUTREACH_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["ats_score", "company_details", "company_name", "experience_context", "job_description", "matched_skills", "resume_summary", "role_title", "strengths", "tone"],
        "required_top_keys": ["tone", "role_title", "company_name", "cover_letter", "linkedin_inmail", "cold_email", "subject_lines"],
        "expects_json": True,
    },
    "self_intro": {
        "system_attr": "SELF_INTRO_SYSTEM_INSTRUCTION",
        "user_attr": "SELF_INTRO_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["candidate_name", "company_details", "company_name", "experience_context", "resume_summary", "role_title", "skills", "strengths"],
        "required_top_keys": ["candidate_name", "role_title", "company_name", "scripts"],
        "expects_json": True,
    },
    "self_intro_practice": {
        "system_attr": "SELF_INTRO_PRACTICE_SYSTEM_INSTRUCTION",
        "user_attr": "SELF_INTRO_PRACTICE_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["company_name", "estimated_speaking_seconds", "practice_text", "resume_context", "role_title", "word_count"],
        "required_top_keys": ["word_count", "estimated_speaking_seconds", "structure_analysis", "clarity_analysis", "length_analysis", "strengths", "improvements", "suggested_revision"],
        "expects_json": True,
    },
    "gd_evaluation": {
        "system_attr": "GD_EVALUATION_SYSTEM_INSTRUCTION",
        "user_attr": "GD_EVALUATION_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["category", "contribution_text", "contribution_type", "topic_description", "topic_title", "word_count"],
        "required_top_keys": ["overall_score", "scores", "criteria_feedback", "strengths", "improvements", "summary_verdict"],
        "expects_json": True,
    },
    "bullet_rewrite": {
        "system_attr": "BULLET_REWRITE_SYSTEM_INSTRUCTION",
        "user_attr": "BULLET_REWRITE_USER_PROMPT_TEMPLATE",
        "required_placeholders": ["target_role", "company_name", "bullets_json"],
        "required_top_keys": ["rewrites"],
        "expects_json": True,
    },
}


class PromptProvider(Protocol):
    """Protocol for prompt execution providers (fake for CI, live for manual runs)."""

    def generate(self, system_instruction: str, user_prompt: str) -> str:
        ...


def _extract_json_block_from_prompt(text: str) -> Optional[str]:
    """
    Extracts the embedded JSON schema block from a rendered or raw prompt template.
    Returns None if no balanced JSON object is found.
    """
    if not text:
        return None
    # Locate the first '{' that looks like a JSON schema block (after a newline or schema cue)
    cue_match = re.search(
        r"(?:structured\s+EXACTLY\s+as\s+follows|matching\s+this\s+schema|JSON\s+format|output\s+schema)[^\n]*\n\s*(\{)",
        text,
        re.IGNORECASE,
    )
    start_idx = cue_match.start(1) if cue_match else text.find("\n{")
    if start_idx == -1:
        start_idx = text.find("{")
    if start_idx == -1:
        return None

    # Find matching closing brace while respecting string literals
    depth = 0
    in_string = False
    escape = False
    for idx in range(start_idx, len(text)):
        ch = text[idx]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if not in_string:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx : idx + 1]
    return None


def _skill_in_text(skill: str, text: str) -> bool:
    """
    Case-insensitive check that a skill appears in text as a standalone token
    (handling symbols like C++, C#, Node.js, CI/CD).
    """
    if not skill or not text:
        return False
    escaped = re.escape(skill.strip())
    pattern = r"(?<![A-Za-z0-9_])" + escaped + r"(?![A-Za-z0-9_])"
    return bool(re.search(pattern, text, re.IGNORECASE))


def extract_skills_from_text(text: str) -> List[str]:
    """Extracts canonical skills present in the given text."""
    found: List[str] = []
    for skill in KNOWN_SKILLS:
        if _skill_in_text(skill, text):
            # Avoid matching plain 'C' when only 'C++' or 'C#' or 'CI/CD' appears
            if skill == "C":
                stripped = re.sub(r"C\+\+|C#|CI/CD", " ", text, flags=re.IGNORECASE)
                if not _skill_in_text("C", stripped):
                    continue
            found.append(skill)
    return found


class FakePromptProvider:
    """
    Deterministic fake provider for CI and offline prompt evaluation.

    It parses the JSON schema embedded inside the rendered user prompt so that
    if a prompt template breaks its JSON structure or drops required keys, the
    generated output reflects that breakage and fails validation.
    """

    def generate(self, system_instruction: str, user_prompt: str) -> str:
        if "json" not in system_instruction.lower():
            return "ERROR: system instruction does not require JSON output."

        json_block = (
            _extract_json_block_from_prompt(system_instruction)
            or _extract_json_block_from_prompt(user_prompt)
        )
        if not json_block:
            return "ERROR: could not locate JSON schema in prompt."

        try:
            schema_obj = json.loads(json_block)
        except json.JSONDecodeError as exc:
            return f"INVALID_JSON_IN_PROMPT_TEMPLATE: {exc}"

        if not isinstance(schema_obj, dict):
            return "ERROR: prompt schema root is not a JSON object."

        # If this is the placement analysis prompt, populate grounded values
        if "resume_analysis" in schema_obj and "job_match" in schema_obj:
            return json.dumps(self._build_grounded_analysis(schema_obj, user_prompt))

        return json.dumps(schema_obj)

    def _build_grounded_analysis(self, schema_obj: Dict[str, Any], user_prompt: str) -> Dict[str, Any]:
        # Extract JD and Resume sections from rendered prompt
        jd_match = re.search(
            r"Job Description \(JD\):\s*(.*?)\s*Candidate Resume Text:",
            user_prompt,
            re.DOTALL,
        )
        resume_match = re.search(
            r"Candidate Resume Text:\s*(.*?)(?:\s*Analyze the inputs|\Z)",
            user_prompt,
            re.DOTALL,
        )
        jd_text = jd_match.group(1).strip() if jd_match else ""
        resume_text = resume_match.group(1).strip() if resume_match else ""

        resume_skills = extract_skills_from_text(resume_text)
        jd_skills = extract_skills_from_text(jd_text)

        matched = [s for s in jd_skills if s in resume_skills]
        if not matched:
            matched = resume_skills[:3]
        missing = [s for s in jd_skills if s not in resume_skills]

        match_pct = int(round((len([s for s in jd_skills if s in resume_skills]) / max(len(jd_skills), 1)) * 100))

        # Compute realistic ATS score from resume richness and JD alignment
        score = 22
        if re.search(r"\bEDUCATION\b", resume_text, re.IGNORECASE):
            score += 10
        if re.search(r"\bEXPERIENCE\b", resume_text, re.IGNORECASE):
            score += 16
        if re.search(r"\bPROJECTS\b", resume_text, re.IGNORECASE):
            score += 10
        if re.search(r"\bSKILLS\b", resume_text, re.IGNORECASE):
            score += 6
        if re.search(r"\d+%|\d+\+|\d+\s*(?:hours|endpoints|records|flows)", resume_text, re.IGNORECASE):
            score += 8
        score += min(len(resume_skills), 6) * 2
        score += int(round(match_pct * 0.12))
        score = max(0, min(95, score))

        result = json.loads(json.dumps(schema_obj))  # deep copy preserving exact schema keys

        ra = result.get("resume_analysis")
        if isinstance(ra, dict):
            if "ats_score" in ra:
                ra["ats_score"] = score
            if "summary" in ra:
                ra["summary"] = f"Candidate demonstrates experience with {', '.join(resume_skills[:4]) or 'foundational coursework'}."
            if "strengths" in ra:
                ra["strengths"] = [
                    f"Shows hands-on familiarity with {s}." for s in (matched[:2] or resume_skills[:2] or ["core coursework"])
                ]
            if "weaknesses" in ra:
                ra["weaknesses"] = [
                    f"Missing target role skill: {s}." for s in (missing[:2] or ["quantified impact metrics"])
                ]
            if "missing_skills" in ra:
                ra["missing_skills"] = missing

        jm = result.get("job_match")
        if isinstance(jm, dict):
            if "match_percentage" in jm:
                jm["match_percentage"] = match_pct
            if "matched_skills" in jm:
                jm["matched_skills"] = matched
            if "missing_skills" in jm:
                jm["missing_skills"] = missing

        if "skill_gap" in result and isinstance(result["skill_gap"], list):
            result["skill_gap"] = [
                {
                    "skill": s,
                    "importance": "High",
                    "difficulty": "Medium",
                    "learning_time": "2 weeks",
                    "learning_resource": f"Official {s} Documentation",
                    "project_suggestion": f"Build a small project using {s}.",
                    "priority": "High",
                }
                for s in missing[:3]
            ]

        return result


class LiveGeminiProvider:
    """Optional live provider for manual prompt evaluation runs (requires GEMINI_API_KEY)."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is required for live prompt evaluation mode.")
        self.model_name = model_name

    def generate(self, system_instruction: str, user_prompt: str) -> str:
        import config
        from google import genai
        from google.genai import types
        from utils.llm.gemini_provider import (
            build_configured_gemini_client,
            get_gemini_request_timeout,
            run_with_timeout,
        )

        timeout_sec = get_gemini_request_timeout()
        client = build_configured_gemini_client(self.api_key, timeout=timeout_sec)
        cfg_kwargs: Dict[str, Any] = {
            "system_instruction": system_instruction,
            "temperature": 0.2,
            "response_mime_type": "application/json",
        }
        try:
            cfg_kwargs["http_options"] = types.HttpOptions(timeout=int(timeout_sec * 1000))
        except Exception:
            pass
        response = run_with_timeout(
            lambda: client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(**cfg_kwargs),
            ),
            timeout_seconds=timeout_sec,
            operation_name=f"LiveGeminiProvider ({self.model_name})",
        )
        return extract_gemini_response_text(response, provider_label="Prompt Eval Gemini")


def get_provider(live: Optional[bool] = None) -> PromptProvider:
    """Returns LiveGeminiProvider only when explicitly enabled; otherwise FakePromptProvider."""
    if live is None:
        live = os.getenv("PROMPT_EVAL_LIVE", "").strip().lower() in ("1", "true", "yes")
    if live:
        return LiveGeminiProvider()
    return FakePromptProvider()


def load_eval_fixtures(path: Optional[Path] = None) -> Dict[str, Any]:
    """Loads fictional resume evaluation fixtures from JSON."""
    fixture_path = Path(path) if path else DEFAULT_FIXTURES_PATH
    with open(fixture_path, "r", encoding="utf-8") as f:
        return json.load(f)


def check_fixture_has_no_real_pii(case: Dict[str, Any]) -> List[str]:
    """
    Verifies a fixture case uses only synthetic/reserved contact details and
    contains no real personal data. Returns a list of violation descriptions.
    """
    violations: List[str] = []
    text = case.get("resume_text", "")

    # Emails must use reserved .invalid or example.com/.org/.net domains
    for email in re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text):
        domain = email.split("@", 1)[1].lower()
        if not (domain.endswith(".invalid") or domain in {"example.com", "example.org", "example.net"}):
            violations.append(f"Non-example email domain in fixture {case.get('id')}: {email}")

    # Phone numbers must be in reserved +1-555-01xx range if present
    for phone in re.findall(r"(?:\+?\d{1,3}[-\s.])?\d{3}[-\s.]\d{4}\b", text):
        if "555-01" not in phone:
            violations.append(f"Non-reserved phone pattern in fixture {case.get('id')}: {phone}")

    # No PAN / SSN / Aadhaar
    if re.search(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", text):
        violations.append(f"PAN-like pattern in fixture {case.get('id')}")
    if re.search(r"\b\d{3}-\d{2}-\d{4}\b", text):
        violations.append(f"SSN-like pattern in fixture {case.get('id')}")

    return violations


def validate_analysis_output(
    raw_output: str,
    case: Dict[str, Any],
) -> Tuple[bool, List[str], Optional[Dict[str, Any]]]:
    """
    Validates raw LLM/provider output against strict JSON parsing, required
    sections, expected score ranges, and input skill grounding.
    """
    errors: List[str] = []
    if not raw_output or not isinstance(raw_output, str):
        return False, ["Empty output from provider."], None

    stripped = raw_output.strip()
    if stripped.startswith("```"):
        errors.append("Output wrapped in markdown code fences; raw JSON required.")

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        return False, [f"Invalid JSON output: {exc}"], None

    if not isinstance(parsed, dict):
        return False, ["Parsed JSON root must be an object."], None

    expected = case.get("expected") or {}
    required_sections = expected.get(
        "required_sections",
        ["resume_analysis", "job_match", "skill_gap", "learning_roadmap"],
    )
    for sec in required_sections:
        if sec not in parsed:
            errors.append(f"Missing required top-level section: '{sec}'")

    # Check resume_analysis fields & score bounds
    ra = parsed.get("resume_analysis")
    if isinstance(ra, dict):
        for req_key in ("ats_score", "summary", "strengths", "weaknesses"):
            if req_key not in ra:
                errors.append(f"Missing resume_analysis.{req_key}")
        ats = ra.get("ats_score")
        ats_range = expected.get("ats_score_range", [0, 100])
        if not isinstance(ats, (int, float)) or not (ats_range[0] <= ats <= ats_range[1]):
            errors.append(f"ats_score {ats!r} outside expected range {ats_range}")
    elif "resume_analysis" in parsed:
        errors.append("resume_analysis must be an object")

    # Check job_match fields, score bounds, and skill grounding
    jm = parsed.get("job_match")
    resume_text = case.get("resume_text", "")
    if isinstance(jm, dict):
        for req_key in ("match_percentage", "matched_skills", "missing_skills"):
            if req_key not in jm:
                errors.append(f"Missing job_match.{req_key}")
        mp = jm.get("match_percentage")
        mp_range = expected.get("match_percentage_range", [0, 100])
        if not isinstance(mp, (int, float)) or not (mp_range[0] <= mp <= mp_range[1]):
            errors.append(f"match_percentage {mp!r} outside expected range {mp_range}")

        matched_skills = jm.get("matched_skills")
        if not isinstance(matched_skills, list):
            errors.append("job_match.matched_skills must be a list")
        else:
            for skill in matched_skills:
                if isinstance(skill, str) and skill.strip() and not _skill_in_text(skill, resume_text):
                    errors.append(f"Matched skill '{skill}' in output does not appear in input resume.")
    elif "job_match" in parsed:
        errors.append("job_match must be an object")

    # Check learning_roadmap length
    roadmap = parsed.get("learning_roadmap")
    expected_weeks = expected.get("roadmap_weeks", 6)
    if isinstance(roadmap, list):
        if len(roadmap) < expected_weeks:
            errors.append(f"learning_roadmap has {len(roadmap)} weeks, expected at least {expected_weeks}")
    elif "learning_roadmap" in parsed:
        errors.append("learning_roadmap must be a list")

    return len(errors) == 0, errors, parsed


def validate_prompt_template_contract(
    prompt_key: str,
    system_instruction: Optional[str] = None,
    user_template: Optional[str] = None,
) -> List[str]:
    """
    Validates that a registered prompt has a version, required placeholders,
    and a parseable JSON output schema (when expects_json=True).
    """
    errors: List[str] = []
    spec = PROMPT_SPECS.get(prompt_key)
    if not spec:
        return [f"Unknown prompt key: '{prompt_key}'"]

    version = prompts.get_prompt_version(prompt_key)
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        errors.append(f"Prompt '{prompt_key}' has invalid or missing semver version: {version!r}")

    sys_text = system_instruction if system_instruction is not None else getattr(prompts, spec["system_attr"], "")
    usr_text = user_template if user_template is not None else getattr(prompts, spec["user_attr"], "")

    if not sys_text.strip():
        errors.append(f"Prompt '{prompt_key}' system instruction is empty.")
    if not usr_text.strip():
        errors.append(f"Prompt '{prompt_key}' user template is empty.")

    for ph in spec["required_placeholders"]:
        if f"{{{ph}}}" not in usr_text:
            errors.append(f"Prompt '{prompt_key}' missing required placeholder '{{{ph}}}'.")

    if spec.get("expects_json"):
        if "json" not in sys_text.lower():
            errors.append(f"Prompt '{prompt_key}' system instruction must specify JSON output.")
        # Render with dummy placeholder values and verify embedded JSON schema parses
        numeric_placeholders = {"word_count", "estimated_speaking_seconds", "ats_score"}
        dummy_kwargs = {
            ph: (120 if ph in numeric_placeholders else f"sample_{ph}")
            for ph in spec["required_placeholders"]
        }
        try:
            rendered = usr_text.format(**dummy_kwargs)
        except Exception as exc:
            errors.append(f"Prompt '{prompt_key}' failed string formatting: {exc}")
            return errors

        try:
            rendered_sys = sys_text.format(**dummy_kwargs) if "{" in sys_text else sys_text
        except Exception:
            rendered_sys = sys_text

        json_block = (
            _extract_json_block_from_prompt(rendered_sys)
            or _extract_json_block_from_prompt(rendered)
        )
        if not json_block:
            errors.append(f"Prompt '{prompt_key}' does not contain a balanced JSON schema block.")
            return errors

        try:
            schema_obj = json.loads(json_block)
        except json.JSONDecodeError as exc:
            errors.append(f"Prompt '{prompt_key}' contains invalid JSON schema: {exc}")
            return errors

        for top_key in spec["required_top_keys"]:
            if top_key not in schema_obj:
                errors.append(f"Prompt '{prompt_key}' JSON schema missing required key '{top_key}'.")

    return errors


def evaluate_all_resume_cases(
    provider: Optional[PromptProvider] = None,
    fixtures_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Runs the analysis prompt against every fictional resume fixture and returns
    a summary report with per-case pass/fail results.
    """
    active_provider = provider or get_provider()
    fixtures = load_eval_fixtures(fixtures_path)
    cases = fixtures.get("cases", [])
    results: List[Dict[str, Any]] = []

    for case in cases:
        wrapped_inputs = prompts.wrap_user_data_blocks(
            {
                "company_name": case["company_name"],
                "company_details": case["company_details"],
                "job_description": case["job_description"],
                "resume_text": case["resume_text"],
            }
        )
        rendered_user = prompts.ANALYSIS_USER_PROMPT_TEMPLATE.format(**wrapped_inputs)
        raw_output = active_provider.generate(prompts.ANALYSIS_SYSTEM_INSTRUCTION, rendered_user)
        passed, errors, parsed = validate_analysis_output(raw_output, case)
        results.append({
            "id": case["id"],
            "passed": passed,
            "errors": errors,
            "ats_score": (parsed or {}).get("resume_analysis", {}).get("ats_score") if isinstance(parsed, dict) else None,
            "match_percentage": (parsed or {}).get("job_match", {}).get("match_percentage") if isinstance(parsed, dict) else None,
        })

    passed_count = sum(1 for r in results if r["passed"])
    return {
        "prompt_version": prompts.get_prompt_version("analysis"),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "failed_cases": len(results) - passed_count,
        "all_passed": passed_count == len(results) and len(results) > 0,
        "results": results,
    }
