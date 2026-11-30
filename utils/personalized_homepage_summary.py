"""
Personalized Homepage Summary Subsystem (utils/personalized_homepage_summary.py)
================================================================================
Generates a concise homepage summary for logged-in students containing:
- Today's most important task
- Upcoming deadlines
- Stale applications requiring follow-up
- Recent score / ATS placement readiness
- One recommended next action
(Issue #808)
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional


def build_personalized_homepage_summary(
    student_id: Optional[str] = None,
    profile_data: Optional[Dict[str, Any]] = None,
    applications: Optional[List[Dict[str, Any]]] = None,
    tasks: Optional[List[Dict[str, Any]]] = None,
    recent_analyses: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Builds a structured personalized homepage summary for a student.
    """
    profile = profile_data or {}
    apps = applications or []
    task_list = tasks or []
    analyses = recent_analyses or []

    # 1. Recent Score / ATS placement readiness
    recent_score: Optional[Dict[str, Any]] = None
    if analyses:
        latest = analyses[0]
        recent_score = {
            "score": latest.get("score") or latest.get("ats_score", 0),
            "role": latest.get("role") or latest.get("target_role", "Software Engineer"),
            "date": latest.get("created_at") or latest.get("date", ""),
            "verdict": latest.get("verdict", "Good match"),
        }
    elif profile.get("latest_ats_score"):
        recent_score = {
            "score": profile.get("latest_ats_score"),
            "role": profile.get("target_role", "Target Role"),
            "date": "Recent",
            "verdict": "On track",
        }

    # 2. Upcoming Deadlines & Stale Applications
    now_utc = datetime.now(timezone.utc)
    upcoming_deadlines: List[Dict[str, Any]] = []
    stale_applications: List[Dict[str, Any]] = []

    for app in apps:
        app_name = app.get("company_name", "Unknown Company")
        role = app.get("role_title", "Role")
        status = app.get("status", "Applied")
        deadline = app.get("deadline") or app.get("application_deadline")

        # Check deadline
        if deadline:
            upcoming_deadlines.append({
                "company": app_name,
                "role": role,
                "deadline": deadline,
                "days_remaining": app.get("days_remaining", 3),
            })

        # Check staleness
        is_stale = app.get("is_stale", False)
        days_inactive = app.get("days_inactive", 0)
        if is_stale or days_inactive >= 14:
            stale_applications.append({
                "application_id": app.get("id") or app.get("application_id"),
                "company": app_name,
                "role": role,
                "status": status,
                "days_inactive": days_inactive if days_inactive > 0 else 14,
                "suggestion": f"Send a polite follow-up inquiry to {app_name} recruiter.",
            })

    # Sort deadlines if any
    upcoming_deadlines = upcoming_deadlines[:3]

    # 3. Today's most important task
    todays_task: Optional[Dict[str, Any]] = None
    if task_list:
        high_prio = [t for t in task_list if t.get("priority", "").lower() == "high" and not t.get("completed")]
        pending = high_prio if high_prio else [t for t in task_list if not t.get("completed")]
        if pending:
            selected = pending[0]
            todays_task = {
                "id": selected.get("id"),
                "title": selected.get("title", "Practice Technical Interview"),
                "category": selected.get("category", "Preparation"),
                "priority": selected.get("priority", "High"),
                "due_today": True,
            }

    if not todays_task:
        todays_task = {
            "title": "Complete your daily 30-min coding & aptitude drill",
            "category": "Preparation",
            "priority": "High",
            "due_today": True,
        }

    # 4. Recommended Next Action
    recommended_action = "Practice a mock interview session to boost your confidence."
    action_url = "/interview"
    if stale_applications:
        stale_top = stale_applications[0]
        recommended_action = f"Follow up on your application to {stale_top['company']} (inactive for {stale_top['days_inactive']} days)."
        action_url = "/tracker"
    elif upcoming_deadlines:
        dl_top = upcoming_deadlines[0]
        recommended_action = f"Finalize and submit your application for {dl_top['company']} before the upcoming deadline."
        action_url = "/tracker"
    elif not recent_score:
        recommended_action = "Upload your resume and analyze it against your dream job role to get an ATS readiness score."
        action_url = "/analyze"

    return {
        "success": True,
        "student_id": student_id or "default_student",
        "generated_at": now_utc.isoformat(),
        "summary": {
            "todays_important_task": todays_task,
            "upcoming_deadlines": upcoming_deadlines,
            "stale_applications": stale_applications,
            "stale_count": len(stale_applications),
            "recent_score": recent_score,
            "recommended_next_action": {
                "text": recommended_action,
                "action_url": action_url,
            },
        },
    }
