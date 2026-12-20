"""
Graduation-Year Preparation Timeline Subsystem (utils/graduation_timeline_service.py)
===================================================================================
Generates personalized semester-by-semester preparation milestones calibrated to
the student's graduation year, degree length, and current academic standing (Issue #801).
"""

import datetime
from typing import Dict, Any, List, Optional

from utils.utc_datetime import utc_now


def calculate_graduation_timeline(
    graduation_year: int,
    current_year: Optional[int] = None,
    current_month: Optional[int] = None,
    target_role: str = "Software Development Engineer",
) -> Dict[str, Any]:
    """
    Computes a tailored preparation roadmap from current date until graduation:
    - Calculates remaining academic years and semesters until campus placement drives.
    - Groups goals into Foundations, Skill Specialization, Internship Sprint, and Full-time Drives.
    - Emits actionable semester checklist and readiness urgency status.
    """
    now = utc_now()
    cur_year = current_year if current_year is not None else now.year
    cur_month = current_month if current_month is not None else now.month

    # Placement season in Indian campuses typically kicks off in July/August of pre-final year (Year 4 start)
    years_remaining = graduation_year - cur_year
    months_remaining = max(1, (graduation_year - cur_year) * 12 + (6 - cur_month))

    semesters_remaining = max(1, min(8, math_sem := int(round(months_remaining / 6.0))))

    # Urgency categorization
    if years_remaining <= 0:
        stage = "Immediate Placement / Off-Campus Drives"
        urgency = "Critical"
    elif years_remaining == 1:
        stage = "Final Year Campus Placements"
        urgency = "High"
    elif years_remaining == 2:
        stage = "Pre-Final Year Internship Sprints"
        urgency = "Medium"
    else:
        stage = "Early Exploration & Fundamentals"
        urgency = "Low"

    milestones: List[Dict[str, Any]] = []

    # Construct semester-by-semester milestones
    for sem in range(1, semesters_remaining + 1):
        sem_number = 8 - (semesters_remaining - sem)
        if sem_number <= 2:
            title = f"Semester {sem_number}: Core Computer Science & Math Fundamentals"
            focus = "Master programming languages (C++/Java/Python), discrete math, and basic data structures."
            deliverables = ["Solve 50 easy LeetCode problems", "Build 1 CLI application in chosen language"]
        elif sem_number <= 4:
            title = f"Semester {sem_number}: Intermediate Algorithms & Development Stack"
            focus = "Object-Oriented Programming, Database Management (SQL), and Web/App development frameworks."
            deliverables = ["Build 1 full-stack web project", "Participate in college coding competitions"]
        elif sem_number <= 6:
            title = f"Semester {sem_number}: Internship Readiness & System Design"
            focus = "Advanced DSA (Trees, Graphs, DP), Open Source contributions, and summer internship drives."
            deliverables = ["Complete resume draft", "Solve 150+ medium LeetCode problems", "Apply for summer internships"]
        else:
            title = f"Semester {sem_number}: Full-Time Placement Sprints & Mock Interviews"
            focus = "Intensive mock interviews, company-specific cheat sheets, aptitude tests, and live drive interviews."
            deliverables = ["Refine resume with verified metrics", "Complete 10 mock technical interviews", "Track active placement drives"]

        milestones.append({
            "semester_number": sem_number,
            "title": title,
            "focus": focus,
            "deliverables": deliverables,
            "is_current": (sem == 1),
        })

    return {
        "success": True,
        "graduation_year": graduation_year,
        "target_role": target_role,
        "years_remaining": max(0, years_remaining),
        "months_remaining": months_remaining,
        "semesters_remaining": semesters_remaining,
        "stage": stage,
        "urgency": urgency,
        "milestones": milestones,
        "advice": (
            f"As a {stage} candidate ({years_remaining} year(s) until {graduation_year}), "
            f"prioritize current semester milestones to maximize placement conversion."
        ),
    }
