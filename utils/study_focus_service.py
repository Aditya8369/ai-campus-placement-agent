"""
Daily Study Focus Timer & Goals Service (utils/study_focus_service.py)
======================================================================
Keeps configurable work/break timer settings, up to 3 daily goals, and
weekly focus-minute / completed-goal totals strictly in the session,
with JSON export and restore.
"""

import copy
from datetime import date, timedelta
import json
from typing import Any, Dict, List, MutableMapping, Optional, Tuple
import uuid

SESSION_STUDY_FOCUS_KEY = "study_focus_state"
MAX_DAILY_GOALS = 3
DEFAULT_WORK_MINUTES = 25
DEFAULT_BREAK_MINUTES = 5


def _today_str(today: Optional[date] = None) -> str:
    return (today or date.today()).isoformat()


def _ensure_state(session_store: MutableMapping[str, Any]) -> Dict[str, Any]:
    raw = session_store.get(SESSION_STUDY_FOCUS_KEY)
    if not isinstance(raw, dict):
        raw = {}
    work_min = int(raw.get("work_minutes") or DEFAULT_WORK_MINUTES)
    break_min = int(raw.get("break_minutes") or DEFAULT_BREAK_MINUTES)
    goals_by_day = raw.get("goals_by_day") if isinstance(raw.get("goals_by_day"), dict) else {}
    focus_by_day = (
        raw.get("focus_minutes_by_day")
        if isinstance(raw.get("focus_minutes_by_day"), dict)
        else {}
    )
    state = {
        "work_minutes": max(1, min(120, work_min)),
        "break_minutes": max(1, min(60, break_min)),
        "goals_by_day": copy.deepcopy(goals_by_day),
        "focus_minutes_by_day": copy.deepcopy(focus_by_day),
    }
    session_store[SESSION_STUDY_FOCUS_KEY] = state
    return state


def _save_state(session_store: MutableMapping[str, Any], state: Dict[str, Any]) -> None:
    session_store[SESSION_STUDY_FOCUS_KEY] = copy.deepcopy(state)
    if hasattr(session_store, "modified"):
        session_store.modified = True


def get_study_focus_state(
    session_store: MutableMapping[str, Any],
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """Return current day's goals, timer config, and 7-day weekly summary."""
    state = _ensure_state(session_store)
    ref_today = today or date.today()
    today_key = ref_today.isoformat()
    today_goals = list(state["goals_by_day"].get(today_key) or [])

    weekly_completed_goals = 0
    weekly_total_goals = 0
    weekly_focus_minutes = 0
    daily_breakdown: List[Dict[str, Any]] = []

    for offset in range(6, -1, -1):
        d = (ref_today - timedelta(days=offset)).isoformat()
        day_goals = list(state["goals_by_day"].get(d) or [])
        done_count = sum(1 for g in day_goals if g.get("completed"))
        mins = int(state["focus_minutes_by_day"].get(d) or 0)
        weekly_completed_goals += done_count
        weekly_total_goals += len(day_goals)
        weekly_focus_minutes += mins
        daily_breakdown.append({
            "date": d,
            "completed_goals": done_count,
            "total_goals": len(day_goals),
            "focus_minutes": mins,
        })

    return {
        "today": today_key,
        "work_minutes": state["work_minutes"],
        "break_minutes": state["break_minutes"],
        "today_goals": today_goals,
        "today_focus_minutes": int(state["focus_minutes_by_day"].get(today_key) or 0),
        "max_daily_goals": MAX_DAILY_GOALS,
        "weekly_summary": {
            "completed_goals": weekly_completed_goals,
            "total_goals": weekly_total_goals,
            "focus_minutes": weekly_focus_minutes,
            "days": daily_breakdown,
        },
    }


def update_timer_config(
    session_store: MutableMapping[str, Any],
    work_minutes: int,
    break_minutes: int,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    state = _ensure_state(session_store)
    state["work_minutes"] = max(1, min(120, int(work_minutes)))
    state["break_minutes"] = max(1, min(60, int(break_minutes)))
    _save_state(session_store, state)
    return get_study_focus_state(session_store, today=today)


def add_daily_goal(
    session_store: MutableMapping[str, Any],
    text: str,
    day_str: Optional[str] = None,
    today: Optional[date] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    clean_text = (text or "").strip()
    if not clean_text:
        return False, "Goal text is required.", get_study_focus_state(session_store, today=today)

    state = _ensure_state(session_store)
    target_day = (day_str or _today_str(today)).strip()
    goals = list(state["goals_by_day"].get(target_day) or [])
    if len(goals) >= MAX_DAILY_GOALS:
        return (
            False,
            f"You can set up to {MAX_DAILY_GOALS} goals per day.",
            get_study_focus_state(session_store, today=today),
        )

    goals.append({
        "id": f"goal_{uuid.uuid4().hex[:8]}",
        "text": clean_text[:180],
        "completed": False,
    })
    state["goals_by_day"][target_day] = goals
    _save_state(session_store, state)
    return True, "", get_study_focus_state(session_store, today=today)


def toggle_daily_goal(
    session_store: MutableMapping[str, Any],
    goal_id: str,
    completed: bool,
    day_str: Optional[str] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    state = _ensure_state(session_store)
    target_day = (day_str or _today_str(today)).strip()
    goals = list(state["goals_by_day"].get(target_day) or [])
    for g in goals:
        if g.get("id") == goal_id:
            g["completed"] = bool(completed)
            break
    state["goals_by_day"][target_day] = goals
    _save_state(session_store, state)
    return get_study_focus_state(session_store, today=today)


def remove_daily_goal(
    session_store: MutableMapping[str, Any],
    goal_id: str,
    day_str: Optional[str] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    state = _ensure_state(session_store)
    target_day = (day_str or _today_str(today)).strip()
    goals = [g for g in (state["goals_by_day"].get(target_day) or []) if g.get("id") != goal_id]
    state["goals_by_day"][target_day] = goals
    _save_state(session_store, state)
    return get_study_focus_state(session_store, today=today)


def record_focus_session(
    session_store: MutableMapping[str, Any],
    minutes: int,
    day_str: Optional[str] = None,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    state = _ensure_state(session_store)
    target_day = (day_str or _today_str(today)).strip()
    added = max(0, int(minutes))
    current = int(state["focus_minutes_by_day"].get(target_day) or 0)
    state["focus_minutes_by_day"][target_day] = current + added
    _save_state(session_store, state)
    return get_study_focus_state(session_store, today=today)


def export_study_focus_json(session_store: MutableMapping[str, Any]) -> str:
    state = _ensure_state(session_store)
    payload = {
        "schema_version": "1.0",
        "work_minutes": state["work_minutes"],
        "break_minutes": state["break_minutes"],
        "goals_by_day": state["goals_by_day"],
        "focus_minutes_by_day": state["focus_minutes_by_day"],
    }
    return json.dumps(payload, indent=2)


def import_study_focus_json(
    raw_json: str,
    session_store: MutableMapping[str, Any],
    today: Optional[date] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    if not raw_json or not isinstance(raw_json, str):
        return False, "Import data is empty.", get_study_focus_state(session_store, today=today)
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        return False, f"Invalid JSON: {exc.msg}", get_study_focus_state(session_store, today=today)

    if not isinstance(parsed, dict):
        return False, "Import JSON must be an object.", get_study_focus_state(session_store, today=today)

    goals_by_day = parsed.get("goals_by_day")
    focus_by_day = parsed.get("focus_minutes_by_day")
    if not isinstance(goals_by_day, dict) or not isinstance(focus_by_day, dict):
        return (
            False,
            "JSON must include 'goals_by_day' and 'focus_minutes_by_day' objects.",
            get_study_focus_state(session_store, today=today),
        )

    for day_k, day_list in goals_by_day.items():
        if not isinstance(day_list, list) or len(day_list) > MAX_DAILY_GOALS:
            return (
                False,
                f"Invalid goals list for {day_k}.",
                get_study_focus_state(session_store, today=today),
            )
        for item in day_list:
            if not isinstance(item, dict) or not item.get("text"):
                return (
                    False,
                    f"Invalid goal entry for {day_k}.",
                    get_study_focus_state(session_store, today=today),
                )

    work_min = max(1, min(120, int(parsed.get("work_minutes") or DEFAULT_WORK_MINUTES)))
    break_min = max(1, min(60, int(parsed.get("break_minutes") or DEFAULT_BREAK_MINUTES)))

    restored_state = {
        "work_minutes": work_min,
        "break_minutes": break_min,
        "goals_by_day": copy.deepcopy(goals_by_day),
        "focus_minutes_by_day": {str(k): max(0, int(v)) for k, v in focus_by_day.items()},
    }
    _save_state(session_store, restored_state)
    return True, "Study focus goals and totals restored.", get_study_focus_state(session_store, today=today)
