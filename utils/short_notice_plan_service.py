"""Short-notice day-by-day interview preparation planner with JSON progress save/restore."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from typing import Any, Dict, Iterable, List, Optional, Union


PILLAR_TEMPLATES: List[Dict[str, str]] = [
    {
        "category": "resume_review",
        "title": "Resume Review & Tailoring",
        "detail": "Audit every bullet point for {role} at {company}, quantify impact, and prepare 60-second walkthroughs.",
    },
    {
        "category": "project_revision",
        "title": "Project Revision & Architecture",
        "detail": "Review your top 2 projects, trade-offs, bottlenecks, and how you would scale them for {company}.",
    },
    {
        "category": "core_topics",
        "title": "Core Technical Topics",
        "detail": "Revise data structures, algorithms, DBMS, OS, networking, and {role}-specific fundamentals.",
    },
    {
        "category": "hr_questions",
        "title": "HR & Behavioral Questions (STAR)",
        "detail": "Draft STAR stories for teamwork, conflict, failure, ownership, and 'Why {company}?'.",
    },
    {
        "category": "mock_session",
        "title": "Timed Mock Interview Session",
        "detail": "Run a timed mock covering coding/technical questions and behavioral answers for {role}.",
    },
]


def _parse_date(value: Union[str, date, datetime]) -> Optional[date]:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _build_task(
    day_num: int,
    idx: int,
    category: str,
    title: str,
    detail: str,
    hours: float,
) -> Dict[str, Any]:
    return {
        "id": f"day-{day_num}-task-{idx}",
        "category": category,
        "title": title,
        "detail": detail,
        "duration_hours": round(hours, 2),
        "completed": False,
    }


def generate_short_notice_plan(
    interview_date: Union[str, date, datetime],
    company: str = "Target Company",
    role: str = "Software Engineer",
    hours_per_day: float = 3.0,
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Generate an adaptive day-by-day interview plan whose length matches ``days_remaining``.

    Adapts structure for:
    - ``sprint``: fewer than 3 days remaining
    - ``standard``: 3 to 14 days remaining
    - ``extended``: more than 14 days remaining
    """
    ref_today = today or date.today()
    parsed_date = _parse_date(interview_date)
    if parsed_date is None:
        return {
            "success": False,
            "is_past_date": False,
            "error": "Please provide a valid interview date in YYYY-MM-DD format.",
        }

    days_remaining = (parsed_date - ref_today).days
    if days_remaining < 0:
        return {
            "success": False,
            "is_past_date": True,
            "days_remaining": days_remaining,
            "error": (
                f"The interview date ({parsed_date.isoformat()}) is in the past. "
                "Please choose today or a future date to generate your prep plan."
            ),
        }

    clean_company = (company or "").strip() or "Target Company"
    clean_role = (role or "").strip() or "Software Engineer"
    try:
        daily_hours = float(hours_per_day)
    except (TypeError, ValueError):
        daily_hours = 3.0
    daily_hours = max(0.5, min(16.0, round(daily_hours, 2)))

    plan_length = max(1, days_remaining)
    if days_remaining < 3:
        mode = "sprint"
        adaptation_note = (
            "Sprint mode (< 3 days): prioritizes high-yield resume, project, core topic, HR, and mock review "
            "while keeping the final day light."
        )
    elif days_remaining <= 14:
        mode = "standard"
        adaptation_note = (
            "Focused mode (3-14 days): balances resume review, project revision, core topics, HR prep, "
            "mock practice, and a light final day."
        )
    else:
        mode = "extended"
        adaptation_note = (
            "Extended mode (> 14 days): sequences deep fundamentals, project/resume mastery, repeated mocks, "
            "HR polish, and a light final day."
        )

    days: List[Dict[str, Any]] = []
    for day_idx in range(1, plan_length + 1):
        current_date = ref_today + timedelta(days=day_idx if days_remaining > 0 else 0)
        is_final_day = day_idx == plan_length
        tasks: List[Dict[str, Any]] = []

        if is_final_day:
            light_hours = min(daily_hours, 1.5)
            if plan_length == 1:
                # Single-day sprint still covers all required pillars lightly/concisely
                per_task = round(max(0.25, daily_hours / 6), 2)
                for t_idx, pillar in enumerate(PILLAR_TEMPLATES, start=1):
                    tasks.append(
                        _build_task(
                            day_idx,
                            t_idx,
                            pillar["category"],
                            pillar["title"],
                            pillar["detail"].format(company=clean_company, role=clean_role),
                            per_task,
                        )
                    )
                tasks.append(
                    _build_task(
                        day_idx,
                        len(tasks) + 1,
                        "final_day",
                        "Light Final Day Wind-Down",
                        f"Do a quick 15-minute formula/notes skim for {clean_company}, verify setup, and rest.",
                        0.5,
                    )
                )
            else:
                tasks.append(
                    _build_task(
                        day_idx,
                        1,
                        "final_day",
                        "Light Final Day Revision & Logistics",
                        (
                            f"Lightly skim your resume highlights, 1-page {clean_company} notes, and STAR cues; "
                            "avoid heavy new topics and rest well."
                        ),
                        round(light_hours * 0.6, 2),
                    )
                )
                tasks.append(
                    _build_task(
                        day_idx,
                        2,
                        "final_day",
                        "Interview Readiness Check",
                        f"Confirm interview link/location, attire, and questions to ask {clean_company} interviewers.",
                        round(light_hours * 0.4, 2),
                    )
                )
            focus = "Light Final Day & Readiness"
            day_hours = round(sum(t["duration_hours"] for t in tasks), 2)
        elif plan_length == 2:
            # 2-day sprint: Day 1 covers Resume, Projects, Core Topics, HR, Mock; Day 2 is Light Final Day
            per_task = round(daily_hours / len(PILLAR_TEMPLATES), 2)
            for t_idx, pillar in enumerate(PILLAR_TEMPLATES, start=1):
                tasks.append(
                    _build_task(
                        day_idx,
                        t_idx,
                        pillar["category"],
                        pillar["title"],
                        pillar["detail"].format(company=clean_company, role=clean_role),
                        per_task,
                    )
                )
            focus = "High-Yield Sprint: Resume, Projects, Core, HR & Mock"
            day_hours = daily_hours
        else:
            # Distribute pillars across non-final days; ensure all 5 core pillars appear at least once
            non_final_days = plan_length - 1
            if day_idx == 1:
                chosen = [PILLAR_TEMPLATES[0], PILLAR_TEMPLATES[1]]
                focus = "Resume Review & Project Revision"
            elif day_idx == non_final_days:
                chosen = [PILLAR_TEMPLATES[4], PILLAR_TEMPLATES[3]]
                focus = "Mock Session & HR Polish"
            else:
                # Cycle through core topics, projects, HR, mocks, resume
                cycle_idx = (day_idx - 2) % len(PILLAR_TEMPLATES)
                primary = PILLAR_TEMPLATES[cycle_idx]
                secondary = PILLAR_TEMPLATES[(cycle_idx + 2) % len(PILLAR_TEMPLATES)]
                chosen = [primary, secondary]
                focus = f"{primary['title']} & {secondary['title']}"

            per_task = round(daily_hours / len(chosen), 2)
            for t_idx, pillar in enumerate(chosen, start=1):
                tasks.append(
                    _build_task(
                        day_idx,
                        t_idx,
                        pillar["category"],
                        pillar["title"],
                        pillar["detail"].format(company=clean_company, role=clean_role),
                        per_task,
                    )
                )
            day_hours = daily_hours

        days.append({
            "day": day_idx,
            "date": current_date.isoformat(),
            "focus": focus,
            "is_light_day": is_final_day,
            "planned_hours": day_hours,
            "tasks": tasks,
        })

    return {
        "success": True,
        "is_past_date": False,
        "interview_date": parsed_date.isoformat(),
        "company": clean_company,
        "role": clean_role,
        "hours_per_day": daily_hours,
        "days_remaining": days_remaining,
        "plan_length": len(days),
        "mode": mode,
        "adaptation_note": adaptation_note,
        "days": days,
    }


def apply_completed_task_ids(plan: Dict[str, Any], completed_ids: Iterable[str]) -> Dict[str, Any]:
    """Apply ``completed_ids`` onto ``plan`` tasks and return updated plan + counts."""
    completed_set = {str(item) for item in (completed_ids or [])}
    total_count = 0
    completed_count = 0

    for day in plan.get("days", []):
        for task in day.get("tasks", []):
            total_count += 1
            is_done = task.get("id") in completed_set
            task["completed"] = is_done
            if is_done:
                completed_count += 1

    return {
        "plan": plan,
        "completed_task_ids": sorted(completed_set),
        "completed_count": completed_count,
        "total_count": total_count,
    }


def serialize_plan_progress(
    plan: Dict[str, Any],
    completed_ids: Optional[Iterable[str]] = None,
) -> str:
    """Serialize a plan and its checked task IDs to JSON."""
    if completed_ids is not None:
        applied = apply_completed_task_ids(json.loads(json.dumps(plan)), completed_ids)
        payload = {
            "version": 1,
            "plan": applied["plan"],
            "completed_task_ids": applied["completed_task_ids"],
        }
    else:
        ticks = [
            task["id"]
            for day in plan.get("days", [])
            for task in day.get("tasks", [])
            if task.get("completed")
        ]
        payload = {
            "version": 1,
            "plan": plan,
            "completed_task_ids": ticks,
        }
    return json.dumps(payload, indent=2)


def restore_plan_progress(raw_data: Union[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Restore a saved interview plan and its checklist ticks from JSON."""
    if isinstance(raw_data, str):
        try:
            parsed = json.loads(raw_data)
        except json.JSONDecodeError as exc:
            return {"success": False, "error": f"Invalid JSON progress file: {exc}"}
    elif isinstance(raw_data, dict):
        parsed = raw_data
    else:
        return {"success": False, "error": "Progress payload must be a JSON string or object."}

    plan = parsed.get("plan") if isinstance(parsed.get("plan"), dict) else parsed
    if not isinstance(plan, dict) or not isinstance(plan.get("days"), list):
        return {"success": False, "error": "Saved file does not contain a valid interview plan."}

    completed_ids = parsed.get("completed_task_ids")
    if completed_ids is None:
        completed_ids = [
            task.get("id")
            for day in plan.get("days", [])
            for task in day.get("tasks", [])
            if task.get("completed") and task.get("id")
        ]

    applied = apply_completed_task_ids(plan, completed_ids)
    return {
        "success": True,
        "plan": applied["plan"],
        "completed_task_ids": applied["completed_task_ids"],
        "completed_count": applied["completed_count"],
        "total_count": applied["total_count"],
    }
