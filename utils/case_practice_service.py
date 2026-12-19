"""
Consulting & Analytics Case / Guesstimate Practice Service (#2219).

Loads curated market-sizing guesstimates and business cases (15+ cases with
difficulty tags), guides students through clarifying -> structuring -> calculating,
evaluates approaches using Gemini AI (with deterministic rubric fallback) across
Structure, Assumptions, and Arithmetic, and reveals the sample framework ONLY
after submission.
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from utils.input_validator import HTML_TAGS_REGEX, ValidationError

logger = logging.getLogger(__name__)

CASE_STUDIES_PATH = Path(__file__).resolve().parents[1] / "data" / "case_guesstimate_cases.json"
VALID_DIFFICULTIES = ("Beginner", "Intermediate", "Advanced")
MAX_SECTION_LEN = 3000


class CasePracticeDataError(ValueError):
    """Raised when the curated case/guesstimate dataset is missing or invalid."""


@lru_cache(maxsize=4)
def _cached_load_cases(resolved_path: str) -> Dict[str, Any]:
    target = Path(resolved_path)
    if not target.exists():
        raise CasePracticeDataError(f"Case practice dataset not found: {target}")

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CasePracticeDataError(f"Invalid JSON in {target}: {exc}") from exc

    cases = payload.get("cases") if isinstance(payload, dict) else None
    if not isinstance(cases, list) or len(cases) < 15:
        raise CasePracticeDataError("Case dataset must contain at least 15 cases.")

    seen_ids = set()
    for item in cases:
        if not isinstance(item, dict):
            raise CasePracticeDataError("Each case entry must be a JSON object.")
        cid = str(item.get("id") or "").strip()
        if not cid or cid in seen_ids:
            raise CasePracticeDataError(f"Missing or duplicate case id: {cid!r}")
        seen_ids.add(cid)
        for req in ("title", "category", "difficulty", "prompt"):
            if not str(item.get(req) or "").strip():
                raise CasePracticeDataError(f"Case {cid!r} missing required field {req!r}")
        if item["difficulty"] not in VALID_DIFFICULTIES:
            raise CasePracticeDataError(
                f"Case {cid!r} has unsupported difficulty {item['difficulty']!r}"
            )
        framework = item.get("sample_framework")
        if not isinstance(framework, dict) or not framework.get("issue_tree"):
            raise CasePracticeDataError(f"Case {cid!r} must include a sample_framework with issue_tree.")

    return payload


def load_case_studies(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Loads and validates curated case and guesstimate problems."""
    target = str((Path(data_path) if data_path else CASE_STUDIES_PATH).resolve())
    return list(_cached_load_cases(target)["cases"])


def _sanitize_section(raw_value: Any, field_name: str, min_len: int = 0) -> str:
    text = "" if raw_value is None else str(raw_value).strip()
    if len(text) > MAX_SECTION_LEN:
        raise ValidationError(
            f"{field_name} cannot exceed {MAX_SECTION_LEN} characters.",
            {field_name: f"Maximum length is {MAX_SECTION_LEN}."},
        )
    cleaned = HTML_TAGS_REGEX.sub(" ", text).replace("<", "").replace(">", "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) < min_len:
        raise ValidationError(
            f"{field_name} must be at least {min_len} characters.",
            {field_name: f"Please provide at least {min_len} characters."},
        )
    return cleaned


def get_public_cases_list(
    difficulty: Optional[str] = None,
    category: Optional[str] = None,
    data_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Returns public case metadata (strictly WITHHOLDING `sample_framework` before submission).
    """
    cases = load_case_studies(data_path=data_path)
    clean_diff = (difficulty or "").strip().capitalize()
    if clean_diff not in VALID_DIFFICULTIES:
        clean_diff = ""
    clean_cat = (category or "").strip().lower()
    if clean_cat == "all":
        clean_cat = ""

    public_list: List[Dict[str, Any]] = []
    for c in cases:
        if clean_diff and c["difficulty"] != clean_diff:
            continue
        if clean_cat and clean_cat not in c["category"].lower():
            continue
        public_list.append(
            {
                "id": c["id"],
                "title": c["title"],
                "category": c["category"],
                "difficulty": c["difficulty"],
                "prompt": c["prompt"],
                "context": c.get("context", ""),
                "clarifying_prompts": list(c.get("clarifying_prompts") or []),
                "key_dimensions": list(c.get("key_dimensions") or []),
            }
        )
    return public_list


def get_case_practice_summary(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Returns difficulty and category distribution across curated cases."""
    cases = load_case_studies(data_path=data_path)
    diff_counts = Counter(c["difficulty"] for c in cases)
    categories = sorted({c["category"] for c in cases})
    return {
        "total_cases": len(cases),
        "difficulties": {d: diff_counts.get(d, 0) for d in VALID_DIFFICULTIES},
        "categories": categories,
    }


def _heuristic_evaluate_case(
    case_item: Dict[str, Any],
    clarifying_text: str,
    structure_text: str,
    assumptions_math_text: str,
) -> Dict[str, Any]:
    """
    Deterministic evaluation fallback scoring Structure, Assumptions, and Arithmetic
    explicitly so evaluation stays reliable without external API access.
    """
    dims = [str(d).lower() for d in (case_item.get("key_dimensions") or [])]
    combined_struct = f"{clarifying_text} {structure_text}".lower()

    # 1. Structure evaluation (MECE segmentation, steps, clarifying scope)
    has_clarifying = len(clarifying_text) >= 15
    struct_markers = len(
        re.findall(
            r"\b(segment|step|branch|factor|funnel|revenue|cost|top-down|bottom-up|formula|driver|split|bucket)\b",
            combined_struct,
        )
    )
    dim_hits = sum(
        1
        for d in dims
        if any(tok in combined_struct for tok in re.findall(r"[a-z]{4,}", d))
    )
    structure_score = 40
    if has_clarifying:
        structure_score += 18
    structure_score += min(24, struct_markers * 8)
    structure_score += min(18, dim_hits * 6)
    structure_score = max(25, min(98, structure_score))

    if structure_score >= 75:
        structure_fb = (
            f"Clear structure: you clarified scope and organized the approach cleanly around drivers ({dim_hits}/{max(1, len(dims))} core dimensions covered)."
        )
    else:
        missing_dims = [
            d for d in (case_item.get("key_dimensions") or [])
            if not any(tok in combined_struct for tok in re.findall(r"[a-z]{4,}", d.lower()))
        ]
        hint = ", ".join(missing_dims[:2]) if missing_dims else "MECE segmentation and clarifying questions"
        structure_fb = (
            f"Structure is partially outlined, but your framework should break the problem more explicitly into {hint} before jumping into numbers."
        )

    # 2. Assumptions evaluation
    math_lower = assumptions_math_text.lower()
    assumption_hits = len(
        re.findall(
            r"\b(assume|assumption|estimate|approx|around|roughly|say|average|avg|share|rate|percent|ratio)\b|%",
            math_lower,
        )
    )
    assumptions_score = max(30, min(96, 38 + min(30, assumption_hits * 10) + (20 if len(assumptions_math_text) >= 50 else 8)))

    if assumptions_score >= 72:
        assumptions_fb = (
            "Reasonable explicit assumptions: you state your baseline estimates and conversion/share rates rather than leaving quantities implicit."
        )
    else:
        assumptions_fb = (
            "Assumptions need clearer justification: explicitly state why you picked each percentage or baseline segment (e.g., population share or utilization rate)."
        )

    # 3. Arithmetic evaluation
    numbers = re.findall(r"\b\d+(?:[.,]\d+)?\s*(?:%|k|m|cr|crore|lakh)?\b", math_lower)
    ops = re.findall(r"[*x×/=+-]", assumptions_math_text)
    has_sanity = bool(re.search(r"\b(sanity|check|cross-check|total|approx|therefore|result|equals)\b|=", math_lower))
    arithmetic_score = max(
        25,
        min(97, 30 + min(30, len(numbers) * 6) + min(22, len(ops) * 7) + (15 if has_sanity else 0)),
    )

    if arithmetic_score >= 72:
        arithmetic_fb = (
            f"Solid arithmetic flow: your calculation chains intermediate numbers step by step ({len(numbers)} numerical quantities referenced) toward a clear final estimate."
        )
    else:
        arithmetic_fb = (
            "Arithmetic step is incomplete or high-level: show each multiplication/division step explicitly with units and end with a quick sanity check."
        )

    overall = int(round((structure_score + assumptions_score + arithmetic_score) / 3))
    strengths: List[str] = []
    improvements: List[str] = []
    if structure_score >= 70:
        strengths.append("Logical structure and problem decomposition")
    else:
        improvements.append("Clarify scope and lay out a MECE issue tree before calculating")
    if assumptions_score >= 70:
        strengths.append("Explicit baseline assumptions")
    else:
        improvements.append("State rationale and sensitivity behind key percentage assumptions")
    if arithmetic_score >= 70:
        strengths.append("Transparent step-by-step arithmetic")
    else:
        improvements.append("Write explicit equations with units and run a sanity check")

    return {
        "overall_score": overall,
        "scores": {
            "structure": structure_score,
            "assumptions": assumptions_score,
            "arithmetic": arithmetic_score,
        },
        "feedback": {
            "structure": structure_fb,
            "assumptions": assumptions_fb,
            "arithmetic": arithmetic_fb,
        },
        "summary": f"Overall case attempt scored {overall}/100 across structure ({structure_score}), assumptions ({assumptions_score}), and arithmetic ({arithmetic_score}).",
        "strengths": strengths or ["Completed full guided case attempt"],
        "improvements": improvements or ["Compare your segments against the sample framework below"],
        "is_fallback": True,
    }


def evaluate_case_submission(
    *,
    case_id: str,
    clarifying_questions: Any = "",
    framework_structure: Any = "",
    assumptions_and_math: Any = "",
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Validates a student's 3-step case/guesstimate submission, evaluates it with AI
    (with deterministic fallback), returns feedback commenting on structure,
    assumptions, and arithmetic, and ONLY THEN reveals `sample_framework`.
    """
    cid = str(case_id or "").strip()
    if not cid:
        raise ValidationError("case_id is required.")

    cases = load_case_studies(data_path=data_path)
    target = next((c for c in cases if c["id"] == cid), None)
    if not target:
        raise KeyError(f"Case '{cid}' not found.")

    clean_clarifying = _sanitize_section(clarifying_questions, "clarifying_questions", min_len=0)
    clean_structure = _sanitize_section(framework_structure, "framework_structure", min_len=10)
    clean_math = _sanitize_section(assumptions_and_math, "assumptions_and_math", min_len=5)

    ai_result: Optional[Dict[str, Any]] = None
    try:
        from utils.gemini import generate_json_response

        system_instruction = (
            "You are a consulting case interviewer evaluating a student's market-sizing or business case attempt. "
            "Return strict JSON with keys: overall_score (0-100), scores ({structure, assumptions, arithmetic}), "
            "feedback ({structure, assumptions, arithmetic}), summary (string), strengths (list of strings), "
            "improvements (list of strings). Feedback MUST comment explicitly on structure, assumptions, and arithmetic."
        )
        prompt = (
            f"Case Title: {target['title']}\n"
            f"Category: {target['category']} | Difficulty: {target['difficulty']}\n"
            f"Prompt: {target['prompt']}\n\n"
            f"Student Clarifying Questions:\n{clean_clarifying or '(None)'}\n\n"
            f"Student Framework / Structure:\n{clean_structure}\n\n"
            f"Student Assumptions & Arithmetic:\n{clean_math}\n"
        )
        parsed = generate_json_response(
            system_instruction=system_instruction,
            prompt=prompt,
            feature="case_practice",
        )
        if (
            isinstance(parsed, dict)
            and isinstance(parsed.get("feedback"), dict)
            and isinstance(parsed.get("scores"), dict)
            and all(k in parsed["feedback"] for k in ("structure", "assumptions", "arithmetic"))
        ):
            sc = parsed["scores"]
            s_val = max(0, min(100, int(round(float(sc.get("structure", 70))))))
            a_val = max(0, min(100, int(round(float(sc.get("assumptions", 70))))))
            m_val = max(0, min(100, int(round(float(sc.get("arithmetic", 70))))))
            ov = max(0, min(100, int(round(float(parsed.get("overall_score", (s_val + a_val + m_val) / 3))))))
            ai_result = {
                "overall_score": ov,
                "scores": {"structure": s_val, "assumptions": a_val, "arithmetic": m_val},
                "feedback": {
                    "structure": str(parsed["feedback"]["structure"]).strip(),
                    "assumptions": str(parsed["feedback"]["assumptions"]).strip(),
                    "arithmetic": str(parsed["feedback"]["arithmetic"]).strip(),
                },
                "summary": str(parsed.get("summary") or f"Evaluated across structure, assumptions, and arithmetic ({ov}/100)."),
                "strengths": [str(x) for x in (parsed.get("strengths") or []) if str(x).strip()][:5] or ["Clear structured effort"],
                "improvements": [str(x) for x in (parsed.get("improvements") or []) if str(x).strip()][:5] or ["Compare approach against the sample framework"],
                "is_fallback": False,
            }
    except Exception as exc:
        logger.info("Using deterministic case evaluation fallback (%s)", exc)

    evaluation = ai_result or _heuristic_evaluate_case(
        target, clean_clarifying, clean_structure, clean_math
    )

    return {
        "case_id": target["id"],
        "title": target["title"],
        "category": target["category"],
        "difficulty": target["difficulty"],
        **evaluation,
        # Revealed strictly after submission (#2219)
        "sample_framework": target["sample_framework"],
    }
