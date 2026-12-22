"""
Quantified Resume Bullet Wizard Service (#2384)
==============================================
Guides students through 5 short metric questions about a task (scale, users,
time saved, accuracy, team size), generates two concise quantified bullet
options without any AI call, omits unknown values cleanly without inventing
numbers, flags approximate guesses for verification, and lets the student edit
and copy the final bullet.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

MAX_TASK_ACTION_LEN = 220
MAX_TOOLS_LEN = 120
MAX_METRIC_LEN = 80

METRIC_QUESTIONS: List[Dict[str, str]] = [
    {
        "id": "scale",
        "label": "Scale / Volume",
        "prompt": "What data volume, requests, or codebase scope did it handle?",
        "placeholder": "e.g., 15,000 records/day or 8 microservices (leave blank if unknown)",
    },
    {
        "id": "users",
        "label": "Users / Audience",
        "prompt": "How many students, customers, or teammates used or benefited from it?",
        "placeholder": "e.g., 450 students or 12 coordinators (leave blank if unknown)",
    },
    {
        "id": "time_saved",
        "label": "Time Saved / Speedup",
        "prompt": "How much time, manual effort, or latency did it reduce?",
        "placeholder": "e.g., 5 hours/week or 38% latency (leave blank if unknown)",
    },
    {
        "id": "accuracy",
        "label": "Accuracy / Reliability",
        "prompt": "Did it improve test coverage, accuracy, or uptime?",
        "placeholder": "e.g., 99.5% uptime or 94% precision (leave blank if unknown)",
    },
    {
        "id": "team_size",
        "label": "Team Size",
        "prompt": "How large was the team you built or shipped this with?",
        "placeholder": "e.g., 4 engineers (leave blank if solo / unknown)",
    },
]

_UNKNOWN_SENTINELS = {
    "",
    "unknown",
    "n/a",
    "na",
    "none",
    "nil",
    "not sure",
    "unsure",
    "don't know",
    "dont know",
    "no idea",
    "-",
    "?",
}

_GUESS_CUE_RE = re.compile(
    r"(?:[~≈]|\b(?:about|approx\.?|approximately|around|roughly|nearly|maybe|probably|guess|estimated|estimate|est\.?)\b)",
    re.IGNORECASE,
)

_WEAK_VERB_PREFIX_RE = re.compile(
    r"^(?:i\s+)?(?:worked\s+on|helped\s+with|assisted\s+in|did|made|responsible\s+for)\s+",
    re.IGNORECASE,
)


class BulletQuantifierError(Exception):
    """Raised when wizard input fails basic validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _is_unknown_value(raw_val: Any) -> bool:
    if raw_val is None:
        return True
    cleaned = re.sub(r"\s+", " ", str(raw_val).strip()).lower()
    return cleaned in _UNKNOWN_SENTINELS


def _clean_metric_value(raw_val: Any, field_label: str) -> Optional[str]:
    if _is_unknown_value(raw_val):
        return None
    cleaned = re.sub(r"\s+", " ", str(raw_val).strip())
    if len(cleaned) > MAX_METRIC_LEN:
        raise BulletQuantifierError(
            f"{field_label} must be {MAX_METRIC_LEN} characters or fewer."
        )
    return cleaned


def _strip_guess_prefix(value: str) -> str:
    """Tidies approximation tokens (e.g., '~400' -> '400') for readable resume copy while flagging."""
    cleaned = re.sub(r"^[~≈]+\s*", "", value).strip()
    return cleaned or value


def _is_truthy(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    return str(val or "").strip().lower() in ("true", "1", "yes", "on")


def _normalize_task_phrase(raw_action: Any) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw_action or "").strip()).lstrip("-*• ").strip()
    if len(cleaned) < 4:
        raise BulletQuantifierError("Please describe what you did (at least 4 characters).")
    if len(cleaned) > MAX_TASK_ACTION_LEN:
        raise BulletQuantifierError(
            f"Task description must be {MAX_TASK_ACTION_LEN} characters or fewer."
        )
    cleaned = cleaned.rstrip(".")
    cleaned = _WEAK_VERB_PREFIX_RE.sub("Engineered ", cleaned)
    return cleaned[0].upper() + cleaned[1:]


def _format_team_phrase(team_val: str) -> str:
    val = team_val.strip()
    if re.fullmatch(r"\d+", val):
        n = int(val)
        return "independently" if n <= 1 else f"with a {n}-person team"
    low = val.lower()
    if low.startswith(("with ", "in ", "across ", "as ")):
        return val
    if any(tok in low for tok in ("team", "squad", "group")) and not low.startswith(("a ", "an ")):
        return f"with a {val}"
    return f"with {val}"


def _format_scale_phrase(scale_val: str) -> str:
    low = scale_val.lower()
    if low.startswith(("across ", "over ", "handling ", "for ")):
        return scale_val
    return f"across {scale_val}"


def _format_users_phrase(users_val: str) -> str:
    val = users_val.strip()
    if re.fullmatch(r"\d+", val):
        return f"serving {val} users"
    low = val.lower()
    if low.startswith(("serving ", "for ", "supporting ", "reaching ")):
        return val
    return f"for {val}"


def _format_time_phrase(time_val: str) -> str:
    low = time_val.lower()
    if any(tok in low for tok in ("save", "saved", "reduc", "cut", "faster", "speed", "from ")):
        return time_val
    return f"saving {time_val}"


def _format_accuracy_phrase(acc_val: str) -> str:
    low = acc_val.lower()
    if any(tok in low for tok in ("achiev", "reach", "accuracy", "uptime", "precision", "coverage", "zero", "0 ")):
        if low.startswith(("with ", "at ", "achieving ")):
            return acc_val
        return f"achieving {acc_val}"
    return f"reaching {acc_val}"


def generate_quantified_bullets(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deterministically builds two quantified resume bullet options from student
    task Q&A without making any AI call and without fabricating unknown numbers.
    """
    if not isinstance(payload, dict):
        raise BulletQuantifierError("Invalid JSON payload.")

    task_phrase = _normalize_task_phrase(payload.get("task_action"))
    tools_raw = re.sub(r"\s+", " ", str(payload.get("tools") or "").strip()).strip(",")
    if len(tools_raw) > MAX_TOOLS_LEN:
        raise BulletQuantifierError(f"Tools field must be {MAX_TOOLS_LEN} characters or fewer.")

    estimated_set = {
        str(x).strip()
        for x in (payload.get("estimated_fields") or [])
        if str(x).strip()
    }

    known_metrics: Dict[str, str] = {}
    omitted_fields: List[str] = []
    flagged_guesses: List[Dict[str, str]] = []

    for q in METRIC_QUESTIONS:
        qid = q["id"]
        cleaned_val = _clean_metric_value(payload.get(qid), q["label"])
        if cleaned_val is None:
            omitted_fields.append(qid)
            continue

        explicit_guess = _is_truthy(payload.get(f"{qid}_is_guess")) or (qid in estimated_set)
        heuristic_guess = bool(_GUESS_CUE_RE.search(cleaned_val))
        display_val = _strip_guess_prefix(cleaned_val) if heuristic_guess else cleaned_val

        known_metrics[qid] = display_val
        if explicit_guess or heuristic_guess:
            flagged_guesses.append(
                {
                    "field": qid,
                    "label": q["label"],
                    "entered_value": cleaned_val,
                    "reason": (
                        f"'{q['label']}' ({cleaned_val}) looks like an estimate — confirm the exact figure from logs, analytics, or mentor notes before submitting."
                    ),
                }
            )

    tools_clause = f" using {tools_raw}" if tools_raw else ""

    # Assemble known metric clauses only (never invent unknown values)
    impact_clauses: List[str] = []
    if "time_saved" in known_metrics:
        impact_clauses.append(_format_time_phrase(known_metrics["time_saved"]))
    if "accuracy" in known_metrics:
        impact_clauses.append(_format_accuracy_phrase(known_metrics["accuracy"]))
    if "scale" in known_metrics:
        impact_clauses.append(_format_scale_phrase(known_metrics["scale"]))
    if "users" in known_metrics:
        impact_clauses.append(_format_users_phrase(known_metrics["users"]))
    if "team_size" in known_metrics:
        impact_clauses.append(_format_team_phrase(known_metrics["team_size"]))

    # Option 1: Outcome-first bullet (leads with task + tools, then strongest quantified impact)
    if impact_clauses:
        opt1_text = f"{task_phrase}{tools_clause}, {', '.join(impact_clauses[:3])}."
        if len(impact_clauses) > 3:
            opt1_text = (
                f"{task_phrase}{tools_clause}, {', '.join(impact_clauses[:2])}, "
                f"and {', '.join(impact_clauses[2:])}."
            )
    else:
        # Clean non-AI fallback template when all metrics are unknown/omitted
        opt1_text = f"{task_phrase}{tools_clause}."

    # Option 2: Scope & execution-framed bullet (team/scale context first, then outcomes)
    scope_parts: List[str] = []
    if "team_size" in known_metrics:
        scope_parts.append(_format_team_phrase(known_metrics["team_size"]))
    if "scale" in known_metrics:
        scope_parts.append(_format_scale_phrase(known_metrics["scale"]))

    outcome_parts: List[str] = []
    if "users" in known_metrics:
        outcome_parts.append(_format_users_phrase(known_metrics["users"]))
    if "time_saved" in known_metrics:
        outcome_parts.append(_format_time_phrase(known_metrics["time_saved"]))
    if "accuracy" in known_metrics:
        outcome_parts.append(_format_accuracy_phrase(known_metrics["accuracy"]))

    all_opt2_parts = scope_parts + outcome_parts
    if all_opt2_parts:
        if "team_size" in known_metrics:
            team_clause = scope_parts[0]
            collab_lead = "Worked" if team_clause.startswith("with ") else "Built"
            prefix = f"{collab_lead} {team_clause} to {task_phrase[0].lower() + task_phrase[1:]}"
            trailing = scope_parts[1:] + outcome_parts
        else:
            prefix = task_phrase
            trailing = all_opt2_parts
        if trailing:
            opt2_text = f"{prefix}{tools_clause} ({'; '.join(trailing)})."
        else:
            opt2_text = f"{prefix}{tools_clause}."
    else:
        opt2_text = (
            f"Delivered {task_phrase[0].lower() + task_phrase[1:]}{tools_clause} "
            f"with documented verification steps."
        )

    options: List[Dict[str, Any]] = [
        {
            "id": "impact_first",
            "label": "Option 1: Outcome & Impact Lead",
            "text": re.sub(r"\s+", " ", opt1_text).strip(),
            "metrics_used": list(known_metrics.keys()),
        },
        {
            "id": "scope_collaborative",
            "label": "Option 2: Scope & Collaboration Lead",
            "text": re.sub(r"\s+", " ", opt2_text).strip(),
            "metrics_used": list(known_metrics.keys()),
        },
    ]

    return {
        "deterministic": True,
        "ai_used": False,
        "used_fallback_template": True,
        "options": options,
        "known_metrics": known_metrics,
        "omitted_fields": omitted_fields,
        "flagged_guesses": flagged_guesses,
        "has_guesses": bool(flagged_guesses),
    }
