"""
Academic Setback Answer Coach (#2323).
======================================
Helps students who have backlogs, a gap year, or low semester scores prepare an
honest, concise, non-defensive interview answer structure:
  - What happened
  - What changed
  - Evidence of improvement
  - One realistic follow-up question to expect

Strict Guarantees:
1. Never invents facts: only facts explicitly supplied by the student are woven
   into the draft; omitted facts are flagged in `missing_information` and left as
   explicit placeholders rather than fabricated details.
2. Session-only / zero persistence: nothing is saved to SQLite, files, logs, or
   long-lived browser storage beyond the active response payload.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from utils.input_validator import HTML_TAGS_REGEX
from utils.prompt_security import (
    build_secure_system_instruction,
    encapsulate_untrusted_input,
    redact_sensitive_information,
    sanitize_untrusted_text,
)

logger = logging.getLogger(__name__)

MAX_SHORT_FIELD_LEN = 140
MAX_FACT_FIELD_LEN = 400

_SITUATION_ALIASES: Dict[str, str] = {
    "backlog": "backlog",
    "backlogs": "backlog",
    "arrear": "backlog",
    "arrears": "backlog",
    "kt": "backlog",
    "gap": "gap",
    "gap_year": "gap",
    "gap-year": "gap",
    "gap year": "gap",
    "break": "gap",
    "study_gap": "gap",
    "low_score": "low_score",
    "low-score": "low_score",
    "low score": "low_score",
    "low_cgpa": "low_score",
    "low cgpa": "low_score",
    "cgpa": "low_score",
    "grades": "low_score",
    "low_semester_score": "low_score",
}

SITUATION_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "backlog",
        "label": "Backlogs / Arrears",
        "summary": "Address active or cleared subject backlogs honestly without hiding or over-apologizing.",
        "fact_prompts": [
            {"key": "backlog_status", "label": "Current status", "placeholder": "cleared or active"},
            {"key": "subject_or_count", "label": "Subject(s) / count", "placeholder": "e.g. 1 backlog in Database Systems"},
            {"key": "timeline_or_next_exam", "label": "Cleared date or next confirmed exam", "placeholder": "e.g. Cleared in Nov 2025 / Next attempt May 2026"},
            {"key": "what_happened", "label": "What happened (1 brief factual line)", "placeholder": "e.g. Missed preparation window due to family medical emergency in semester 4"},
            {"key": "what_changed", "label": "What you changed", "placeholder": "e.g. Switched to weekly problem sets and solved past papers with peers"},
            {"key": "evidence_of_improvement", "label": "Evidence of improvement", "placeholder": "e.g. Cleared the subject in first re-attempt and scored 8.1 SGPA next term"},
        ],
    },
    {
        "id": "gap",
        "label": "Gap Year / Academic Break",
        "summary": "Explain the period transparently, note genuine focus or responsibility, and highlight readiness.",
        "fact_prompts": [
            {"key": "gap_duration_or_dates", "label": "Exact dates / duration", "placeholder": "e.g. June 2024 – April 2025 (10 months)"},
            {"key": "what_happened", "label": "Reason for the break", "placeholder": "e.g. Took time to support family healthcare / prepare for entrance exams"},
            {"key": "what_changed", "label": "What you built or changed during/after", "placeholder": "e.g. Structured daily 3-hour DSA and backend coding schedule"},
            {"key": "evidence_of_improvement", "label": "Evidence of readiness today", "placeholder": "e.g. Built a REST inventory tracker in Python and solved 150 practice problems"},
        ],
    },
    {
        "id": "low_score",
        "label": "Low Semester Score / Low CGPA",
        "summary": "Share the official score with scale clearly, own the shift in approach, and show recent proof.",
        "fact_prompts": [
            {"key": "score_with_scale", "label": "Score with scale", "placeholder": "e.g. 6.4 / 10 CGPA (or 5.8 SGPA in Semester 2)"},
            {"key": "what_happened", "label": "Brief context (without blaming)", "placeholder": "e.g. Struggled transitioning to core theory subjects in year one"},
            {"key": "what_changed", "label": "What study/work habit changed", "placeholder": "e.g. Focused on hands-on implementations, office hours, and weekly reviews"},
            {"key": "evidence_of_improvement", "label": "Recent proof of skills / upward trend", "placeholder": "e.g. Semester 6–7 average improved to 7.9 SGPA and shipped capstone API"},
        ],
    },
]

_SITUATION_META: Dict[str, Dict[str, Any]] = {item["id"]: item for item in SITUATION_CATALOG}

_NUM_OR_PCT_RE = re.compile(r"\b\d+(?:\.\d+)?%?")
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def get_setback_situations() -> List[Dict[str, Any]]:
    """Returns supported academic setback situations and their factual input prompts."""
    return [dict(item) for item in SITUATION_CATALOG]


def normalize_situation(raw_situation: Optional[str]) -> str:
    """Validates and normalizes a situation identifier to 'backlog', 'gap', or 'low_score'."""
    key = re.sub(r"\s+", " ", str(raw_situation or "")).strip().lower()
    canonical = _SITUATION_ALIASES.get(key)
    if not canonical:
        raise ValueError(
            "Invalid situation. Choose one of: 'backlog', 'gap', or 'low_score'."
        )
    return canonical


def _clean_fact(raw_val: Any, *, max_len: int, field_label: str) -> str:
    if raw_val is None:
        return ""
    text = HTML_TAGS_REGEX.sub(" ", str(raw_val)).replace("<", " ").replace(">", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        raise ValueError(f"{field_label} must be at most {max_len} characters.")
    return text


def _ensure_period(text: str) -> str:
    cleaned = text.strip()
    if not cleaned:
        return ""
    if cleaned[-1] in ".!?":
        return cleaned
    return cleaned + "."


def sanitize_setback_facts(situation: str, raw_facts: Any) -> Dict[str, str]:
    """Sanitizes user-provided factual inputs without inventing or filling defaults."""
    if raw_facts is None:
        raw_facts = {}
    if not isinstance(raw_facts, dict):
        raise ValueError("facts must be a JSON object.")

    facts: Dict[str, str] = {
        "what_happened": _clean_fact(
            raw_facts.get("what_happened") or raw_facts.get("reason") or raw_facts.get("context"),
            max_len=MAX_FACT_FIELD_LEN,
            field_label="What happened",
        ),
        "what_changed": _clean_fact(
            raw_facts.get("what_changed") or raw_facts.get("action_taken"),
            max_len=MAX_FACT_FIELD_LEN,
            field_label="What changed",
        ),
        "evidence_of_improvement": _clean_fact(
            raw_facts.get("evidence_of_improvement")
            or raw_facts.get("evidence")
            or raw_facts.get("recent_proof"),
            max_len=MAX_FACT_FIELD_LEN,
            field_label="Evidence of improvement",
        ),
    }

    if situation == "backlog":
        raw_status = _clean_fact(
            raw_facts.get("backlog_status") or raw_facts.get("status"),
            max_len=40,
            field_label="Backlog status",
        ).lower()
        if raw_status in ("cleared", "passed", "resolved", "none active", "0 active"):
            facts["backlog_status"] = "cleared"
        elif raw_status in ("active", "pending", "ongoing", "current", "open"):
            facts["backlog_status"] = "active"
        else:
            facts["backlog_status"] = ""
        facts["subject_or_count"] = _clean_fact(
            raw_facts.get("subject_or_count") or raw_facts.get("subjects") or raw_facts.get("count"),
            max_len=MAX_SHORT_FIELD_LEN,
            field_label="Subject or backlog count",
        )
        facts["timeline_or_next_exam"] = _clean_fact(
            raw_facts.get("timeline_or_next_exam") or raw_facts.get("timeline") or raw_facts.get("next_exam_date"),
            max_len=MAX_SHORT_FIELD_LEN,
            field_label="Timeline or next exam date",
        )
    elif situation == "gap":
        facts["gap_duration_or_dates"] = _clean_fact(
            raw_facts.get("gap_duration_or_dates") or raw_facts.get("dates") or raw_facts.get("duration"),
            max_len=MAX_SHORT_FIELD_LEN,
            field_label="Gap dates or duration",
        )
    elif situation == "low_score":
        facts["score_with_scale"] = _clean_fact(
            raw_facts.get("score_with_scale") or raw_facts.get("cgpa") or raw_facts.get("score"),
            max_len=80,
            field_label="Score with scale",
        )

    return facts


def detect_missing_facts(situation: str, facts: Dict[str, str]) -> List[Dict[str, str]]:
    """
    Flags missing or incomplete facts so the answer stays honest and never invents details.
    """
    missing: List[Dict[str, str]] = []

    if situation == "backlog":
        if not facts.get("backlog_status"):
            missing.append({
                "field": "backlog_status",
                "label": "Backlog status (cleared vs. active)",
                "reason": "Interviewers expect an unambiguous statement on whether the backlog is already cleared or still active.",
            })
        if not facts.get("subject_or_count"):
            missing.append({
                "field": "subject_or_count",
                "label": "Subject(s) or count",
                "reason": "Specify how many backlogs or which subject(s) were affected instead of vague phrasing.",
            })
        if not facts.get("timeline_or_next_exam"):
            hint = (
                "State your confirmed next exam attempt date."
                if facts.get("backlog_status") == "active"
                else "State when it was cleared or your confirmed exam timeline."
            )
            missing.append({
                "field": "timeline_or_next_exam",
                "label": "Cleared date or next exam timeline",
                "reason": hint,
            })
    elif situation == "gap":
        if not facts.get("gap_duration_or_dates"):
            missing.append({
                "field": "gap_duration_or_dates",
                "label": "Dates or duration of the gap",
                "reason": "Name the exact month/year range or duration so timeline checks match your resume.",
            })
    elif situation == "low_score":
        score_val = facts.get("score_with_scale", "")
        if not score_val:
            missing.append({
                "field": "score_with_scale",
                "label": "Official score with grading scale",
                "reason": "Give your exact CGPA/percentage and scale (for example out of 10 or 100%).",
            })
        elif not any(tok in score_val.lower() for tok in ("/", "out of", "%", "cgpa", "gpa", "percent")):
            missing.append({
                "field": "score_with_scale",
                "label": "Grading scale for the score",
                "reason": "Include the scale (e.g. out of 10 or percentage) alongside the raw number.",
            })

    if not facts.get("what_happened"):
        missing.append({
            "field": "what_happened",
            "label": "What happened (brief factual reason)",
            "reason": "Provide a 1-sentence factual reason without blaming instructors or teammates.",
        })
    if not facts.get("what_changed"):
        missing.append({
            "field": "what_changed",
            "label": "What changed in your approach",
            "reason": "Describe the concrete habit, schedule, or study adjustment you made afterward.",
        })
    if not facts.get("evidence_of_improvement"):
        missing.append({
            "field": "evidence_of_improvement",
            "label": "Evidence of improvement",
            "reason": "Add verifiable proof (such as a cleared result, upward grade trend, or real project built).",
        })

    return missing


def _select_followup_question(situation: str, facts: Dict[str, str]) -> Tuple[str, str]:
    """Selects exactly one realistic follow-up question to expect plus handling advice."""
    if situation == "backlog":
        if facts.get("backlog_status") == "active":
            return (
                "When is your next scheduled attempt to clear the active backlog, and how are you balancing it with placement onboarding?",
                "Give only the confirmed exam month/date if known, state your weekly preparation routine, and never promise a pass before results are published.",
            )
        return (
            "What specifically changed in your preparation between failing that exam and clearing it?",
            "Point directly to the concrete habit change you entered and the subject/study step that prevented repeat issues.",
        )
    if situation == "gap":
        return (
            "How did you keep your core technical problem-solving skills sharp during that period away from formal academics?",
            "Reference only the real projects, practice routine, or responsibilities you actually completed during that window.",
        )
    return (
        "How can we be confident your technical fundamentals are strong despite the earlier low score?",
        "Acknowledge the official score briefly, then walk through one concrete recent project or improved semester proof you actually achieved.",
    )


def _build_deterministic_draft(situation: str, facts: Dict[str, str]) -> Dict[str, Any]:
    """Builds an honest, strictly fact-grounded structure from supplied facts alone."""
    missing = detect_missing_facts(situation, facts)
    missing_fields = {m["field"] for m in missing}

    # 1. What happened (strictly from entered facts + verified context)
    what_happened_parts: List[str] = []
    if situation == "backlog":
        status = facts.get("backlog_status")
        subj = facts.get("subject_or_count")
        timeline = facts.get("timeline_or_next_exam")
        if status == "cleared" and subj:
            lead = f"I had {subj}, which is now cleared"
            if timeline:
                lead += f" ({timeline})"
            what_happened_parts.append(_ensure_period(lead))
        elif status == "active" and subj:
            lead = f"I currently have {subj} still active"
            if timeline:
                lead += f" (scheduled/timeline: {timeline})"
            what_happened_parts.append(_ensure_period(lead))
        elif status == "cleared":
            lead = "I previously had a backlog that is now cleared"
            if timeline:
                lead += f" ({timeline})"
            what_happened_parts.append(_ensure_period(lead))
        elif status == "active":
            lead = "I currently have an active backlog"
            if timeline:
                lead += f" (timeline: {timeline})"
            what_happened_parts.append(_ensure_period(lead))
        elif subj:
            what_happened_parts.append(_ensure_period(f"I had a backlog situation involving {subj}"))
    elif situation == "gap":
        dates = facts.get("gap_duration_or_dates")
        if dates:
            what_happened_parts.append(_ensure_period(f"I took an academic gap of {dates}"))
    elif situation == "low_score":
        score = facts.get("score_with_scale")
        if score:
            what_happened_parts.append(_ensure_period(f"My recorded score is {score}"))

    if facts.get("what_happened"):
        what_happened_parts.append(_ensure_period(facts["what_happened"]))

    what_happened_text = " ".join(p for p in what_happened_parts if p).strip()
    what_happened_provided = bool(facts.get("what_happened"))
    if not what_happened_text:
        what_happened_text = "[Missing fact: briefly state what happened using only true context.]"

    # 2. What changed
    if facts.get("what_changed"):
        what_changed_text = _ensure_period(facts["what_changed"])
        what_changed_provided = True
    else:
        what_changed_text = "[Missing fact: describe what concrete study or work habit you changed.]"
        what_changed_provided = False

    # 3. Evidence of improvement
    if facts.get("evidence_of_improvement"):
        evidence_text = _ensure_period(facts["evidence_of_improvement"])
        evidence_provided = True
    else:
        evidence_text = "[Missing fact: add verifiable proof such as a cleared grade, later score, or real project.]"
        evidence_provided = False

    # Concise draft: combine ONLY sections backed by real facts (never invent missing sentences)
    provided_sentences: List[str] = []
    if what_happened_provided or what_happened_parts:
        provided_sentences.append(what_happened_text)
    if what_changed_provided:
        provided_sentences.append(what_changed_text)
    if evidence_provided:
        provided_sentences.append(evidence_text)

    if provided_sentences:
        concise_draft = " ".join(provided_sentences).strip()
    else:
        concise_draft = (
            "[No facts entered yet — add your real context, what you changed, and verifiable proof "
            "above to assemble a grounded answer.]"
        )

    followup_q, followup_tip = _select_followup_question(situation, facts)

    return {
        "situation": situation,
        "situation_label": _SITUATION_META[situation]["label"],
        "structure": {
            "what_happened": {
                "text": what_happened_text,
                "provided": what_happened_provided,
            },
            "what_changed": {
                "text": what_changed_text,
                "provided": what_changed_provided,
            },
            "evidence_of_improvement": {
                "text": evidence_text,
                "provided": evidence_provided,
            },
        },
        "concise_draft": concise_draft,
        "follow_up_question": followup_q,
        "how_to_handle_followup": followup_tip,
        "missing_information": missing,
        "missing_fields": sorted(missing_fields),
        "has_missing_information": len(missing) > 0,
        "grounded_facts_used": {k: v for k, v in facts.items() if v},
        "persisted": False,
        "source": "deterministic_grounded",
    }


def _verify_ai_grounding(ai_payload: Dict[str, Any], facts: Dict[str, str], missing_fields: set) -> bool:
    """
    Ensures any optional AI rewrite stays faithful to provided facts:
    - Does not introduce new numbers/percentages/years absent from user facts.
    - Does not fabricate answers for missing core pillars.
    """
    if not isinstance(ai_payload, dict):
        return False

    required_keys = ("what_happened", "what_changed", "evidence_of_improvement", "concise_draft", "follow_up_question")
    for k in required_keys:
        if not isinstance(ai_payload.get(k), str) or not ai_payload[k].strip():
            return False

    # Do not let AI invent content when a core pillar was omitted by the user
    if "what_happened" in missing_fields and "missing" not in ai_payload["what_happened"].lower():
        return False
    if "what_changed" in missing_fields and "missing" not in ai_payload["what_changed"].lower():
        return False
    if "evidence_of_improvement" in missing_fields and "missing" not in ai_payload["evidence_of_improvement"].lower():
        return False

    # Every numeric token (scores, counts, percentages, years) in AI draft must exist in user facts
    facts_corpus = " ".join(v for v in facts.values() if v)
    allowed_numbers = set(_NUM_OR_PCT_RE.findall(facts_corpus)) | set(_YEAR_RE.findall(facts_corpus))
    ai_corpus = " ".join(
        [
            ai_payload["what_happened"],
            ai_payload["what_changed"],
            ai_payload["evidence_of_improvement"],
            ai_payload["concise_draft"],
        ]
    )
    ai_numbers = set(_NUM_OR_PCT_RE.findall(ai_corpus))
    ungrounded = ai_numbers - allowed_numbers
    if ungrounded:
        logger.debug(f"Academic coach rejected AI draft with ungrounded numeric tokens: {len(ungrounded)}")
        return False

    return True


def draft_academic_setback_answer(
    *,
    situation: str,
    facts: Optional[Dict[str, Any]] = None,
    use_ai: bool = False,
) -> Dict[str, Any]:
    """
    Produces a grounded, honest, concise interview answer structure and expected follow-up
    for a student's academic setback (`backlog`, `gap`, or `low_score`).
    Inputs are sanitized and processed strictly in-memory for the current request only.
    """
    norm_situation = normalize_situation(situation)
    clean_facts = sanitize_setback_facts(norm_situation, facts)
    base_result = _build_deterministic_draft(norm_situation, clean_facts)

    if not use_ai or not any(clean_facts.values()):
        return base_result

    try:
        from utils.gemini import generate_json_response, is_ai_configured

        if not is_ai_configured():
            return base_result

        safe_facts_json = sanitize_untrusted_text(json.dumps(clean_facts, ensure_ascii=False), max_length=2500)
        encapsulated = encapsulate_untrusted_input(safe_facts_json, document_type="candidate_academic_facts")

        system_instruction = build_secure_system_instruction(
            "You are a concise, ethical placement interview coach. "
            "Draft an honest, non-defensive answer for a student explaining an academic setback. "
            "STRICT GROUNDING RULE: Use ONLY facts present in <candidate_academic_facts>. "
            "NEVER invent dates, grades, subjects, backlog status, projects, companies, or numbers. "
            "If any field in <candidate_academic_facts> is empty, keep '[Missing fact]' for that section. "
            "Return valid JSON only with keys: what_happened, what_changed, evidence_of_improvement, concise_draft, follow_up_question."
        )
        prompt = (
            f"Situation: {_SITUATION_META[norm_situation]['label']} ({norm_situation})\n"
            f"Missing fields flagged: {base_result['missing_fields']}\n"
            f"{encapsulated}\n\n"
            "Output strict JSON only matching those 5 string keys. Keep concise_draft under 110 words."
        )
        ai_res = generate_json_response(
            system_instruction=system_instruction,
            prompt=prompt,
            feature="academic_setback_coach",
        )
        ai_res = redact_sensitive_information(ai_res)
        if _verify_ai_grounding(ai_res, clean_facts, set(base_result["missing_fields"])):
            base_result["structure"]["what_happened"]["text"] = ai_res["what_happened"].strip()
            base_result["structure"]["what_changed"]["text"] = ai_res["what_changed"].strip()
            base_result["structure"]["evidence_of_improvement"]["text"] = ai_res["evidence_of_improvement"].strip()
            base_result["concise_draft"] = ai_res["concise_draft"].strip()
            base_result["follow_up_question"] = ai_res["follow_up_question"].strip()
            base_result["source"] = "ai_grounded"
    except Exception as exc:
        logger.debug(f"Academic setback AI polish fell back to deterministic grounded draft: {type(exc).__name__}")

    return base_result
