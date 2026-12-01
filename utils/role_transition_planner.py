"""
Role Transition Planner Subsystem (utils/role_transition_planner.py)
===================================================================
Maps transferable skills between origin and target roles, calculates transition
feasibility scores, identifies prerequisite gap skills, and generates phased
transition roadmaps for students pivoting career directions (Issue #800).
"""

import math
import logging
from typing import Dict, Any, List, Set, Optional

logger = logging.getLogger(__name__)

# Standard domain skill mappings for common transitions
ROLE_SKILL_DOMAINS = {
    "software_engineer": {
        "core": ["Data Structures", "Algorithms", "Git", "REST APIs", "Clean Code"],
        "languages": ["Python", "Java", "C++", "JavaScript", "Go"],
        "frameworks": ["Django", "Spring Boot", "React", "Node.js"],
    },
    "data_analyst": {
        "core": ["SQL", "Excel", "Data Cleaning", "Data Visualization", "Descriptive Statistics"],
        "tools": ["Tableau", "PowerBI", "Pandas", "NumPy"],
    },
    "machine_learning_engineer": {
        "core": ["Machine Learning", "Deep Learning", "Linear Algebra", "Calculus", "Model Evaluation"],
        "frameworks": ["PyTorch", "TensorFlow", "Scikit-Learn", "Hugging Face"],
        "data": ["Pandas", "SQL", "Feature Engineering"],
    },
    "qa_engineer": {
        "core": ["Test Automation", "Manual Testing", "Selenium", "Test Cases", "Bug Tracking"],
        "tools": ["Postman", "Jira", "Jenkins", "PyTest"],
    },
    "frontend_developer": {
        "core": ["HTML5", "CSS3", "JavaScript", "Responsive Design", "Web Performance"],
        "frameworks": ["React", "Vue", "TypeScript", "Tailwind CSS"],
    },
    "backend_developer": {
        "core": ["REST APIs", "Databases", "Authentication", "System Design", "Microservices"],
        "tools": ["Docker", "PostgreSQL", "Redis", "Kafka"],
    },
    "devops_engineer": {
        "core": ["CI/CD", "Linux Administration", "Infrastructure as Code", "Containerization", "Monitoring"],
        "tools": ["Docker", "Kubernetes", "Terraform", "GitHub Actions", "Prometheus"],
    },
}


def normalize_role_key(role_name: str) -> str:
    """Normalizes role names to canonical lookup keys."""
    clean = re_sub = role_name.lower().strip().replace("-", "_").replace(" ", "_")
    for key in ROLE_SKILL_DOMAINS:
        if key in clean or clean in key:
            return key
    return clean


def plan_role_transition(
    current_role: str,
    target_role: str,
    candidate_skills: Optional[List[str]] = None,
    target_timeline_months: int = 6,
) -> Dict[str, Any]:
    """
    Computes a comprehensive role transition plan:
    - Identifies transferable skills already possessed or common to both roles.
    - Identifies primary and secondary skill gaps.
    - Calculates a Feasibility Score (0 - 100) based on skill overlap.
    - Constructs a structured, 3-phase transition roadmap (Foundation, Building, Portfolio & Applications).
    """
    current_key = normalize_role_key(current_role)
    target_key = normalize_role_key(target_role)

    c_skills_set = {s.lower().strip() for s in (candidate_skills or [])}

    # Extract target role requirements
    target_domain = ROLE_SKILL_DOMAINS.get(target_key, {})
    all_target_skills: List[str] = []
    for cat, slist in target_domain.items():
        all_target_skills.extend(slist)

    if not all_target_skills:
        all_target_skills = ["Core Concepts", "Problem Solving", "Domain Tools", "Applied Projects"]

    # Extract current role skills
    current_domain = ROLE_SKILL_DOMAINS.get(current_key, {})
    all_current_skills: List[str] = []
    for cat, slist in current_domain.items():
        all_current_skills.extend(slist)

    # Transferable skills: skills candidate has or shared between roles
    transferable_skills = []
    for skill in all_target_skills:
        if skill.lower() in c_skills_set or any(skill.lower() in cs.lower() for cs in all_current_skills):
            transferable_skills.append(skill)

    gap_skills = [s for s in all_target_skills if s not in transferable_skills]

    # Feasibility Score calculation
    total_target = max(1, len(all_target_skills))
    transfer_ratio = len(transferable_skills) / total_target
    timeline_factor = min(1.0, target_timeline_months / 6.0)

    base_feasibility = int((transfer_ratio * 60) + (timeline_factor * 25) + 20)
    feasibility_score = max(25, min(95, base_feasibility))


    # Phase roadmap construction
    months_per_phase = max(1, target_timeline_months // 3)
    phases = [
        {
            "phase": 1,
            "title": "Foundation & Core Prerequisites",
            "duration": f"Months 1-{months_per_phase}",
            "focus": "Master core syntax, theoretical underpinnings, and setup developer environment.",
            "milestone_skills": gap_skills[: len(gap_skills) // 2 or 1],
            "action_items": [
                f"Complete introductory courses and tutorials covering foundational concepts.",
                "Build initial exercises and small script demos.",
            ],
        },
        {
            "phase": 2,
            "title": "Applied Project Building & Deep Dives",
            "duration": f"Months {months_per_phase + 1}-{months_per_phase * 2}",
            "focus": "Build end-to-end projects solving realistic domain problems.",
            "milestone_skills": gap_skills[len(gap_skills) // 2 :],
            "action_items": [
                f"Construct 2 full-scale portfolio projects targeting {target_role}.",
                "Publish clean, documented repositories to GitHub with architecture diagrams.",
            ],
        },
        {
            "phase": 3,
            "title": "Interview Practice & Placement Targeting",
            "duration": f"Months {months_per_phase * 2 + 1}-{target_timeline_months}",
            "focus": "Targeted resume tailoring, mock interviews, and active campus drives.",
            "milestone_skills": ["Technical Interviewing", "System Architecture", "Storytelling Pivots"],
            "action_items": [
                f"Revise resume framing transferable experience from {current_role} toward {target_role}.",
                "Practice mock behavioral and technical interview scenarios.",
            ],
        },
    ]

    return {
        "success": True,
        "current_role": current_role,
        "target_role": target_role,
        "timeline_months": target_timeline_months,
        "feasibility_score": feasibility_score,
        "transferable_skills": transferable_skills,
        "gap_skills": gap_skills,
        "total_target_skills": len(all_target_skills),
        "phases": phases,
        "summary": (
            f"Transitioning from {current_role} to {target_role} has a {feasibility_score}% feasibility rating. "
            f"You possess {len(transferable_skills)} transferable skill(s) with {len(gap_skills)} target gap skill(s) to acquire."
        ),
    }
