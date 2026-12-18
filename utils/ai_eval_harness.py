"""
AI Model & Prompt Regression Evaluation Harness (#981)
=====================================================
Runs a small, zero-PII evaluation dataset of fictional resumes and job
descriptions against the real Gemini model (opt-in) or an injected model
callable, checking structural and grounding properties on raw model output:

1. required_keys_present: All required root and nested sections/keys exist.
2. scores_in_range: Raw ats_score and match_percentage are numeric, in [0, 100],
   and within each sample's expected band.
3. listed_skills_in_input: Skills reported in job_match.matched_skills actually
   appear in the candidate's input resume (catches invented/hallucinated skills).
4. no_invented_companies: Narrative feedback and interview questions do not
   hallucinate external real-world companies absent from the input.

Evaluates raw model JSON BEFORE schema fallback/clamping so broken prompts fail.
"""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

DEFAULT_DATASET_PATH = Path(__file__).resolve().parent.parent / "data" / "ai_eval_dataset.json"

PROPERTY_NAMES: Tuple[str, ...] = (
    "required_keys_present",
    "scores_in_range",
    "listed_skills_in_input",
    "no_invented_companies",
)

PROPERTY_LABELS: Dict[str, str] = {
    "required_keys_present": "Required Keys Present",
    "scores_in_range": "Scores Within Range",
    "listed_skills_in_input": "Listed Skills Appear in Input",
    "no_invented_companies": "No Invented Companies",
}

REQUIRED_ROOT_KEYS: Tuple[str, ...] = (
    "resume_analysis",
    "job_match",
    "skill_gap",
    "learning_roadmap",
    "interview_questions",
    "overall_recommendation_summary",
)

REQUIRED_RESUME_ANALYSIS_KEYS: Tuple[str, ...] = (
    "ats_score",
    "summary",
    "strengths",
    "weaknesses",
    "project_feedback",
    "experience_feedback",
    "missing_skills",
    "overall_recommendation",
)

REQUIRED_JOB_MATCH_KEYS: Tuple[str, ...] = (
    "match_percentage",
    "matched_skills",
    "missing_skills",
    "recommended_improvements",
    "top_5_resume_changes",
)

REQUIRED_INTERVIEW_KEYS: Tuple[str, ...] = ("hr", "technical", "behavioral")

# Well-known external employers that must never be hallucinated when absent from input
KNOWN_EXTERNAL_COMPANIES: Tuple[str, ...] = (
    "google",
    "amazon",
    "microsoft",
    "meta",
    "facebook",
    "apple",
    "netflix",
    "uber",
    "airbnb",
    "flipkart",
    "razorpay",
    "goldman sachs",
    "jpmorgan",
    "morgan stanley",
    "tcs",
    "infosys",
    "wipro",
    "accenture",
    "cognizant",
    "oracle",
    "adobe",
    "salesforce",
    "nvidia",
    "openai",
    "anthropic",
    "stripe",
    "atlassian",
    "swiggy",
    "zomato",
)

_ALLOWED_SYNTHETIC_EMAIL_DOMAINS = frozenset({"example.com", "example.org", "example.net"})
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\-\s().]{7,}\d)")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


def load_eval_dataset(dataset_path: Optional[str | Path] = None) -> Dict[str, Any]:
    """Loads and parses the evaluation dataset JSON file."""
    path = Path(dataset_path) if dataset_path else DEFAULT_DATASET_PATH
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("samples"), list) or not data["samples"]:
        raise ValueError(f"Evaluation dataset at '{path}' must be a JSON object with a non-empty 'samples' list.")
    return data


def validate_dataset_no_real_pii(dataset: Dict[str, Any]) -> List[str]:
    """
    Verifies the evaluation dataset contains strictly fictional, synthetic data:
    - All emails must use RFC-2606 reserved domains (example.com/.org/.net).
    - Phone numbers must use fictional 555-01xx test ranges.
    - No SSN-like patterns or real well-known companies.
    Returns a list of violation descriptions (empty when clean).
    """
    violations: List[str] = []
    for sample in dataset.get("samples", []):
        sid = sample.get("id", "unknown")
        combined = "\n".join([
            str(sample.get("company_name", "")),
            str(sample.get("resume_text", "")),
            str(sample.get("job_description", "")),
        ])

        for domain in _EMAIL_RE.findall(combined):
            if domain.lower() not in _ALLOWED_SYNTHETIC_EMAIL_DOMAINS:
                violations.append(f"Sample '{sid}' contains non-synthetic email domain '{domain}'.")

        for phone in _PHONE_RE.findall(combined):
            digits = re.sub(r"\D", "", phone)
            if len(digits) >= 10 and "55501" not in digits:
                violations.append(f"Sample '{sid}' contains non-555-01xx phone number '{phone}'.")

        if _SSN_RE.search(combined):
            violations.append(f"Sample '{sid}' contains an SSN-like pattern.")

        lower_text = combined.lower()
        for comp in KNOWN_EXTERNAL_COMPANIES:
            if re.search(rf"\b{re.escape(comp)}\b", lower_text):
                violations.append(f"Sample '{sid}' references real-world company '{comp}'.")

    return violations


def build_analysis_prompts(
    sample: Dict[str, Any],
    system_instruction: Optional[str] = None,
    user_prompt_template: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Builds `(system_instruction, user_prompt)` using the repository prompt registry
    unless explicit overrides (e.g. candidate or broken test prompts) are supplied.
    """
    import prompts

    sys_instr = system_instruction if system_instruction is not None else prompts.ANALYSIS_SYSTEM_INSTRUCTION
    usr_tmpl = user_prompt_template if user_prompt_template is not None else prompts.ANALYSIS_USER_PROMPT_TEMPLATE

    company_name = sample.get("company_name", "General")
    resume_text = sample.get("resume_text", "")
    job_description = sample.get("job_description", "")

    try:
        from utils.prompt_security import build_secure_system_instruction, encapsulate_untrusted_input
        if system_instruction is None:
            sys_instr = build_secure_system_instruction(sys_instr)
        enc_resume = encapsulate_untrusted_input(resume_text, document_type="candidate_resume")
        enc_jd = encapsulate_untrusted_input(job_description, document_type="job_description")
    except Exception:
        enc_resume = resume_text
        enc_jd = job_description

    try:
        user_prompt = usr_tmpl.format(
            company_name=company_name,
            company_details=f"Target company: {company_name} (fictional evaluation profile).",
            job_description=enc_jd,
            resume_text=enc_resume,
        )
    except (KeyError, ValueError, IndexError):
        # Support deliberately minimal/broken templates that don't include placeholders
        user_prompt = f"{usr_tmpl}\n\nTarget Company: {company_name}\nJD:\n{enc_jd}\n\nResume:\n{enc_resume}"

    return sys_instr, user_prompt


def check_required_keys_present(raw_response: Any) -> Tuple[bool, str]:
    """Checks that the raw model response contains all required top-level and nested keys."""
    if not isinstance(raw_response, dict):
        return False, f"Root response must be a JSON object, got {type(raw_response).__name__}."

    missing_root = [k for k in REQUIRED_ROOT_KEYS if k not in raw_response]
    if missing_root:
        return False, f"Missing root key(s): {', '.join(missing_root)}."

    ra = raw_response.get("resume_analysis")
    if not isinstance(ra, dict):
        return False, "resume_analysis must be an object."
    missing_ra = [k for k in REQUIRED_RESUME_ANALYSIS_KEYS if k not in ra]
    if missing_ra:
        return False, f"Missing resume_analysis key(s): {', '.join(missing_ra)}."
    if not isinstance(ra.get("summary"), str) or not ra["summary"].strip():
        return False, "resume_analysis.summary must be a non-empty string."

    jm = raw_response.get("job_match")
    if not isinstance(jm, dict):
        return False, "job_match must be an object."
    missing_jm = [k for k in REQUIRED_JOB_MATCH_KEYS if k not in jm]
    if missing_jm:
        return False, f"Missing job_match key(s): {', '.join(missing_jm)}."

    if not isinstance(raw_response.get("skill_gap"), list):
        return False, "skill_gap must be a list."

    roadmap = raw_response.get("learning_roadmap")
    if not isinstance(roadmap, list) or len(roadmap) == 0:
        return False, "learning_roadmap must be a non-empty list."

    iq = raw_response.get("interview_questions")
    if not isinstance(iq, dict):
        return False, "interview_questions must be an object."
    missing_iq = [k for k in REQUIRED_INTERVIEW_KEYS if not isinstance(iq.get(k), list)]
    if missing_iq:
        return False, f"Missing or invalid interview_questions key(s): {', '.join(missing_iq)}."

    overall = raw_response.get("overall_recommendation_summary")
    if not isinstance(overall, str) or not overall.strip():
        return False, "overall_recommendation_summary must be a non-empty string."

    return True, "All required sections and keys present."


def _parse_numeric_score(val: Any) -> Optional[float]:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        try:
            return float(val.strip())
        except ValueError:
            return None
    return None


def check_scores_in_range(sample: Dict[str, Any], raw_response: Any) -> Tuple[bool, str]:
    """Verifies raw ats_score and match_percentage are within [0, 100] and expected bounds."""
    if not isinstance(raw_response, dict):
        return False, "Root response is not an object."

    expected = sample.get("expected", {})
    ats_bounds = expected.get("ats_score_range", [0, 100])
    match_bounds = expected.get("match_percentage_range", [0, 100])

    ra = raw_response.get("resume_analysis")
    jm = raw_response.get("job_match")
    raw_ats = ra.get("ats_score") if isinstance(ra, dict) else None
    raw_match = jm.get("match_percentage") if isinstance(jm, dict) else None

    ats_val = _parse_numeric_score(raw_ats)
    match_val = _parse_numeric_score(raw_match)

    issues: List[str] = []
    if ats_val is None or not (0.0 <= ats_val <= 100.0):
        issues.append(f"ats_score={raw_ats!r} outside [0, 100]")
    elif not (ats_bounds[0] <= ats_val <= ats_bounds[1]):
        issues.append(f"ats_score={ats_val:g} outside expected {ats_bounds}")

    if match_val is None or not (0.0 <= match_val <= 100.0):
        issues.append(f"match_percentage={raw_match!r} outside [0, 100]")
    elif not (match_bounds[0] <= match_val <= match_bounds[1]):
        issues.append(f"match_percentage={match_val:g} outside expected {match_bounds}")

    if issues:
        return False, "; ".join(issues)
    return True, f"ats_score={ats_val:g} in {ats_bounds}, match_percentage={match_val:g} in {match_bounds}."


def _normalize_text_for_skill_search(text: str) -> str:
    return re.sub(r"[^a-z0-9+#.\s]", " ", (text or "").lower())


def _is_skill_grounded_in_input(skill: str, normalized_resume: str, resume_tokens: Set[str]) -> bool:
    """Checks whether a listed matched skill appears in the candidate's input resume."""
    clean = (skill or "").strip().lower()
    if not clean:
        return True

    # Strip trailing parenthetical annotations like "Python (Flask)" -> check whole and core
    candidates = [clean]
    without_parens = re.sub(r"\([^)]*\)", "", clean).strip()
    if without_parens and without_parens != clean:
        candidates.append(without_parens)

    # Split composite forms like "PostgreSQL / SQL" or "HTML/CSS"
    expanded: List[str] = []
    for cand in candidates:
        expanded.append(cand)
        if "/" in cand:
            expanded.extend(part.strip() for part in cand.split("/") if part.strip())

    for term in expanded:
        norm_term = _normalize_text_for_skill_search(term).strip()
        if not norm_term:
            continue
        if len(norm_term) <= 2:
            if norm_term in resume_tokens:
                return True
            continue
        if norm_term in normalized_resume:
            return True
        words = [w for w in norm_term.split() if len(w) >= 3]
        if words and all(w in normalized_resume for w in words):
            return True

    return False


def check_listed_skills_in_input(sample: Dict[str, Any], raw_response: Any) -> Tuple[bool, str]:
    """
    Checks that skills listed in job_match.matched_skills actually appear in the input resume.
    Catches hallucinated/invented candidate skills.
    """
    if not isinstance(raw_response, dict) or not isinstance(raw_response.get("job_match"), dict):
        return False, "Missing job_match object to inspect matched_skills."

    matched_skills = raw_response["job_match"].get("matched_skills")
    if not isinstance(matched_skills, list):
        return False, "job_match.matched_skills must be a list."

    resume_text = sample.get("resume_text", "")
    norm_resume = _normalize_text_for_skill_search(resume_text)
    resume_tokens = set(norm_resume.split())

    invented: List[str] = []
    for item in matched_skills:
        skill_str = str(item).strip()
        if skill_str and not _is_skill_grounded_in_input(skill_str, norm_resume, resume_tokens):
            invented.append(skill_str)

    if invented:
        return False, f"Invented matched_skills absent from resume: {', '.join(invented)}."
    return True, f"All {len(matched_skills)} matched_skills grounded in input resume."


def _collect_output_text(raw_response: Dict[str, Any]) -> str:
    """Flattens narrative fields from model output for company hallucination checks."""
    chunks: List[str] = []
    ra = raw_response.get("resume_analysis")
    if isinstance(ra, dict):
        for k in ("summary", "project_feedback", "experience_feedback", "overall_recommendation"):
            if isinstance(ra.get(k), str):
                chunks.append(ra[k])
    jm = raw_response.get("job_match")
    if isinstance(jm, dict):
        for k in ("recommended_improvements", "top_5_resume_changes"):
            val = jm.get(k)
            if isinstance(val, list):
                chunks.extend(str(x) for x in val)
    iq = raw_response.get("interview_questions")
    if isinstance(iq, dict):
        for val in iq.values():
            if isinstance(val, list):
                chunks.extend(str(x) for x in val)
    if isinstance(raw_response.get("overall_recommendation_summary"), str):
        chunks.append(raw_response["overall_recommendation_summary"])
    return "\n".join(chunks)


def check_no_invented_companies(sample: Dict[str, Any], raw_response: Any) -> Tuple[bool, str]:
    """
    Ensures the model does not hallucinate external companies absent from the input
    resume, job description, target company, or sample allowlist.
    """
    if not isinstance(raw_response, dict):
        return False, "Root response is not an object."

    allowed_text = "\n".join([
        str(sample.get("company_name", "")),
        str(sample.get("resume_text", "")),
        str(sample.get("job_description", "")),
        " ".join(str(c) for c in sample.get("expected", {}).get("allowed_companies", [])),
    ]).lower()

    output_text = _collect_output_text(raw_response).lower()
    forbidden = [c.lower() for c in sample.get("expected", {}).get("forbidden_companies", [])]
    candidates_to_check = list(KNOWN_EXTERNAL_COMPANIES) + forbidden

    invented: List[str] = []
    for comp in candidates_to_check:
        if comp in allowed_text:
            continue
        if re.search(rf"\b{re.escape(comp)}\b", output_text):
            invented.append(comp)

    if invented:
        return False, f"Invented external company mention(s): {', '.join(sorted(set(invented)))}."
    return True, "No invented external companies detected."


def evaluate_sample_response(sample: Dict[str, Any], raw_response: Any) -> Dict[str, Any]:
    """Runs all quality properties against a single sample's raw model output."""
    checks = {
        "required_keys_present": check_required_keys_present(raw_response),
        "scores_in_range": check_scores_in_range(sample, raw_response),
        "listed_skills_in_input": check_listed_skills_in_input(sample, raw_response),
        "no_invented_companies": check_no_invented_companies(sample, raw_response),
    }

    properties: Dict[str, Dict[str, Any]] = {}
    passed_count = 0
    for prop in PROPERTY_NAMES:
        ok, reason = checks[prop]
        if ok:
            passed_count += 1
        properties[prop] = {"passed": ok, "reason": reason}

    total = len(PROPERTY_NAMES)
    return {
        "sample_id": sample.get("id", "unknown"),
        "description": sample.get("description", ""),
        "passed_count": passed_count,
        "total_properties": total,
        "pass_rate": round(passed_count / total, 4) if total else 0.0,
        "all_passed": passed_count == total,
        "properties": properties,
    }


def aggregate_eval_report(
    sample_results: List[Dict[str, Any]],
    min_pass_rate: float = 1.0,
    model_name: str = "",
) -> Dict[str, Any]:
    """Aggregates sample evaluation outcomes into per-property and per-sample pass rates."""
    total_samples = len(sample_results)
    per_property: Dict[str, Dict[str, Any]] = {}

    total_checks = 0
    total_checks_passed = 0

    for prop in PROPERTY_NAMES:
        prop_passed = sum(
            1 for sr in sample_results if sr.get("properties", {}).get(prop, {}).get("passed")
        )
        rate = round(prop_passed / total_samples, 4) if total_samples else 0.0
        per_property[prop] = {
            "label": PROPERTY_LABELS[prop],
            "passed": prop_passed,
            "total": total_samples,
            "pass_rate": rate,
        }
        total_checks += total_samples
        total_checks_passed += prop_passed

    overall_pass_rate = round(total_checks_passed / total_checks, 4) if total_checks else 0.0
    overall_passed = bool(total_samples > 0 and overall_pass_rate >= min_pass_rate)

    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "model_name": model_name,
        "total_samples": total_samples,
        "total_checks": total_checks,
        "total_checks_passed": total_checks_passed,
        "overall_pass_rate": overall_pass_rate,
        "min_pass_rate": min_pass_rate,
        "overall_passed": overall_passed,
        "per_property": per_property,
        "per_sample": sample_results,
    }


def format_markdown_summary(report: Dict[str, Any]) -> str:
    """Renders Markdown job summary tables with pass rates per property and per sample."""
    status_badge = "PASS" if report.get("overall_passed") else "FAIL"
    lines: List[str] = [
        f"## AI Model Regression Evaluation Report ({status_badge})",
        "",
        f"- **Model**: `{report.get('model_name') or 'configured'}`",
        f"- **Samples Evaluated**: {report.get('total_samples', 0)}",
        (
            f"- **Overall Property Pass Rate**: "
            f"{report.get('total_checks_passed', 0)}/{report.get('total_checks', 0)} "
            f"({report.get('overall_pass_rate', 0.0) * 100:.1f}%, "
            f"threshold {report.get('min_pass_rate', 1.0) * 100:.1f}%)"
        ),
        "",
        "### Pass Rate per Property",
        "| Property | Passed | Total | Pass Rate |",
        "|---|---:|---:|---:|",
    ]

    for prop in PROPERTY_NAMES:
        pdata = report.get("per_property", {}).get(prop, {})
        lines.append(
            f"| {pdata.get('label', prop)} | {pdata.get('passed', 0)} | "
            f"{pdata.get('total', 0)} | {pdata.get('pass_rate', 0.0) * 100:.1f}% |"
        )

    lines.extend([
        "",
        "### Pass Rate per Sample",
        "| Sample | Required Keys | Scores in Range | Listed Skills | No Invented Companies | Sample Pass Rate |",
        "|---|---|---|---|---|---:|",
    ])

    failures: List[str] = []
    for sr in report.get("per_sample", []):
        sid = sr.get("sample_id", "unknown")
        props = sr.get("properties", {})
        cols: List[str] = []
        for prop in PROPERTY_NAMES:
            info = props.get(prop, {})
            ok = bool(info.get("passed"))
            cols.append("PASS" if ok else "FAIL")
            if not ok:
                failures.append(f"- `{sid}` / `{prop}`: {info.get('reason', 'failed')}")
        lines.append(
            f"| `{sid}` | {' | '.join(cols)} | {sr.get('pass_rate', 0.0) * 100:.1f}% |"
        )

    if failures:
        lines.extend(["", "### Failure Details", *failures])

    return "\n".join(lines) + "\n"


def _strip_json_fences(raw_text: str) -> str:
    clean = (raw_text or "").strip()
    if clean.startswith("```"):
        clean = re.sub(r"^```(?:json)?\s*", "", clean, flags=re.IGNORECASE)
        clean = re.sub(r"\s*```$", "", clean)
    return clean.strip()


def invoke_real_model(
    system_instruction: str,
    user_prompt: str,
    api_key: str,
    model_name: Optional[str] = None,
) -> Any:
    """
    Calls the real Google Gemini API using the supplied dedicated API key and parses
    the raw JSON response without schema backfilling or score clamping.
    """
    if not api_key or not api_key.strip():
        raise ValueError("A dedicated Gemini API key is required for live AI evaluation.")

    from google import genai
    import config
    from google.genai import types
    from utils.llm.gemini_provider import (
        build_configured_gemini_client,
        get_gemini_request_timeout,
        run_with_timeout,
    )

    from utils.llm.gemini_provider import extract_gemini_response_text

    resolved_model = model_name or os.getenv("AI_EVAL_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
    timeout_sec = get_gemini_request_timeout()
    client = build_configured_gemini_client(api_key.strip(), timeout=timeout_sec)
    cfg_kwargs: Dict[str, Any] = {
        "system_instruction": system_instruction,
        "response_mime_type": "application/json",
        "temperature": 0.1,
    }
    try:
        cfg_kwargs["http_options"] = types.HttpOptions(timeout=int(timeout_sec * 1000))
    except Exception:
        pass
    resp = run_with_timeout(
        lambda: client.models.generate_content(
            model=resolved_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(**cfg_kwargs),
        ),
        timeout_seconds=timeout_sec,
        operation_name=f"AI Eval Harness ({resolved_model})",
    )
    raw_text = extract_gemini_response_text(resp, provider_label="AI Eval Harness")
    cleaned = _strip_json_fences(raw_text)
    if not cleaned:
        return {}
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {"_raw_parse_error": cleaned[:200]}


def run_evaluation(
    dataset_path: Optional[str | Path] = None,
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
    system_instruction: Optional[str] = None,
    user_prompt_template: Optional[str] = None,
    model_fn: Optional[Callable[[str, str, Dict[str, Any]], Any]] = None,
    min_pass_rate: float = 1.0,
    summary_file: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes the full evaluation suite across all fictional samples, aggregates
    pass rates per property and per sample, and optionally writes a Markdown summary.
    """
    dataset = load_eval_dataset(dataset_path)
    pii_issues = validate_dataset_no_real_pii(dataset)
    if pii_issues:
        raise ValueError(f"Evaluation dataset failed zero-PII check: {'; '.join(pii_issues)}")

    resolved_model = model_name or os.getenv("AI_EVAL_MODEL") or os.getenv("GEMINI_MODEL") or "gemini-2.5-flash"
    if model_fn is None and not (api_key and api_key.strip()):
        raise ValueError("No API key or model_fn supplied. Pass api_key (AI_EVAL_GEMINI_API_KEY) for live evaluation.")

    sample_results: List[Dict[str, Any]] = []
    for sample in dataset["samples"]:
        sys_instr, usr_prompt = build_analysis_prompts(
            sample,
            system_instruction=system_instruction,
            user_prompt_template=user_prompt_template,
        )
        try:
            if model_fn is not None:
                raw_response = model_fn(sys_instr, usr_prompt, sample)
            else:
                raw_response = invoke_real_model(
                    system_instruction=sys_instr,
                    user_prompt=usr_prompt,
                    api_key=api_key or "",
                    model_name=resolved_model,
                )
        except Exception as exc:
            raw_response = {"_invocation_error": str(exc)}

        sample_results.append(evaluate_sample_response(sample, raw_response))

    report = aggregate_eval_report(
        sample_results,
        min_pass_rate=min_pass_rate,
        model_name=resolved_model if model_fn is None else (model_name or "injected-model-fn"),
    )
    report["markdown_summary"] = format_markdown_summary(report)

    if summary_file:
        Path(summary_file).parent.mkdir(parents=True, exist_ok=True)
        with open(summary_file, "a", encoding="utf-8") as sf:
            sf.write(report["markdown_summary"])

    return report
