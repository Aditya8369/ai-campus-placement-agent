"""
Soft Skills Assessment Tracker (utils/soft_skills_assessor.py)
==============================================================
Provides a self-assessment framework for placement-critical soft skills:
Communication, Problem-Solving, Teamwork, Time Management, and Leadership.
Returns scored results with percentile bands, gap analysis, and tailored
improvement recommendations. (Issue #806)
"""

from typing import Dict, Any, List, Optional

# ---------------------------------------------------------------------------
# Skill definitions and rubrics
# ---------------------------------------------------------------------------

SOFT_SKILLS: Dict[str, Dict[str, Any]] = {
    "communication": {
        "display_name": "Communication",
        "description": "Ability to convey ideas clearly in spoken and written form.",
        "max_score": 10,
        "rubric": {
            1: "Struggles to express ideas; frequent misunderstandings.",
            3: "Basic communication with minor clarity issues.",
            5: "Communicates adequately in most professional settings.",
            7: "Communicates clearly and confidently; adapts tone to audience.",
            10: "Exceptional communicator; persuasive, empathetic, and precise.",
        },
        "improvement_tips": [
            "Practice speaking aloud for 5 minutes daily on current affairs.",
            "Record mock interview answers and replay them to self-assess.",
            "Join a Toastmasters club or college debate society.",
            "Read one business news article and summarise it in 3 sentences.",
        ],
        "placement_relevance": "Critical — evaluated in every interview round and GD.",
    },
    "problem_solving": {
        "display_name": "Problem-Solving",
        "description": "Structured approach to identifying, analysing, and resolving challenges.",
        "max_score": 10,
        "rubric": {
            1: "Struggles to break problems into steps; needs constant guidance.",
            3: "Can solve familiar problems with help.",
            5: "Applies standard frameworks to moderately complex problems.",
            7: "Quickly analyses root causes and proposes multiple solutions.",
            10: "Excels at novel, ambiguous problems; generates creative solutions.",
        },
        "improvement_tips": [
            "Solve at least 3 LeetCode/HackerRank problems per week.",
            "Use the STAR framework when narrating problem-solving stories.",
            "Study case studies from consulting firms (BCG, McKinsey).",
            "Practice root cause analysis (5-Whys technique) on everyday issues.",
        ],
        "placement_relevance": "Very High — tested in coding rounds and HR situational questions.",
    },
    "teamwork": {
        "display_name": "Teamwork & Collaboration",
        "description": "Ability to work effectively within diverse teams toward shared goals.",
        "max_score": 10,
        "rubric": {
            1: "Prefers working alone; conflicts with team members often.",
            3: "Cooperates when required; limited initiative in group settings.",
            5: "Contributes reliably in team projects with minimal conflict.",
            7: "Proactively supports teammates; handles team conflicts maturely.",
            10: "Natural team player; elevates the whole group's performance.",
        },
        "improvement_tips": [
            "Participate in hackathons or open-source projects with teams.",
            "Prepare 2 STAR stories highlighting your contribution to team success.",
            "Volunteer to lead or coordinate a college club or project.",
            "Practice active listening — summarise what teammates say before responding.",
        ],
        "placement_relevance": "High — assessed in GD rounds and behavioural interviews.",
    },
    "time_management": {
        "display_name": "Time Management",
        "description": "Ability to plan, prioritise, and execute tasks efficiently under pressure.",
        "max_score": 10,
        "rubric": {
            1: "Frequently misses deadlines; poor sense of task priority.",
            3: "Meets deadlines with reminders; often reactive rather than proactive.",
            5: "Manages most tasks on time with a basic to-do system.",
            7: "Uses structured planning; rarely misses deadlines under pressure.",
            10: "Masters prioritisation; consistently delivers high-quality work ahead of time.",
        },
        "improvement_tips": [
            "Use a weekly planner or digital calendar (Google Calendar).",
            "Apply the Eisenhower Matrix to triage tasks by urgency and importance.",
            "Time-box your study sessions using the Pomodoro Technique.",
            "Prepare a STAR story about managing competing deadlines.",
        ],
        "placement_relevance": "High — signals reliability and professionalism to recruiters.",
    },
    "leadership": {
        "display_name": "Leadership",
        "description": "Ability to inspire, guide, and take ownership in professional settings.",
        "max_score": 10,
        "rubric": {
            1: "Avoids responsibility; waits for others to take initiative.",
            3: "Takes limited initiative; needs encouragement to lead.",
            5: "Steps up when asked; completes responsibilities adequately.",
            7: "Takes ownership proactively; motivates peers during challenges.",
            10: "Visionary leader; creates followership and drives meaningful outcomes.",
        },
        "improvement_tips": [
            "Take on a leadership role in a college project or club.",
            "Prepare STAR stories for Amazon's Leadership Principles.",
            "Read 'Leaders Eat Last' or 'Start with Why' (Simon Sinek).",
            "Mentor a junior student — teaching builds leadership competence.",
        ],
        "placement_relevance": "Very High — explicitly tested in Amazon, Deloitte, and management roles.",
    },
}

BAND_LABELS = [
    (90, "Excellent — Placement-Ready"),
    (70, "Good — Minor Gaps"),
    (50, "Average — Needs Focused Practice"),
    (30, "Below Average — Significant Improvement Required"),
    (0, "Critical — Requires Immediate Attention"),
]


def _band_label(percentage: float) -> str:
    for threshold, label in BAND_LABELS:
        if percentage >= threshold:
            return label
    return BAND_LABELS[-1][1]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def assess_soft_skills(
    scores: Dict[str, int],
    student_name: str = "",
) -> Dict[str, Any]:
    """
    Evaluates a student's self-assessed soft skill scores.

    Args:
        scores: Dict mapping skill key (e.g. "communication") to score (1–10).
        student_name: Optional name for the report header.

    Returns:
        Structured assessment with per-skill feedback, overall band, and
        prioritised improvement recommendations.
    """
    results = []
    total_earned = 0
    total_possible = 0
    priority_gaps: List[Dict[str, Any]] = []

    for skill_key, skill_meta in SOFT_SKILLS.items():
        raw_score = scores.get(skill_key, 0)
        # Clamp to valid range
        clamped = max(1, min(10, int(raw_score))) if raw_score else 0
        max_s = skill_meta["max_score"]
        pct = round((clamped / max_s) * 100, 1) if clamped else 0.0
        band = _band_label(pct)

        # Find the rubric descriptor just below or equal to the score
        rubric_desc = skill_meta["rubric"].get(
            max(k for k in skill_meta["rubric"] if k <= clamped) if clamped else 1,
            "Score not provided.",
        )

        entry = {
            "skill_key": skill_key,
            "display_name": skill_meta["display_name"],
            "score": clamped,
            "max_score": max_s,
            "percentage": pct,
            "band": band,
            "rubric_descriptor": rubric_desc,
            "placement_relevance": skill_meta["placement_relevance"],
            "improvement_tips": skill_meta["improvement_tips"],
        }
        results.append(entry)

        if clamped:
            total_earned += clamped
            total_possible += max_s
        else:
            total_possible += max_s

        # Gaps: score below 7 out of 10 (70%)
        if clamped < 7:
            priority_gaps.append({
                "skill": skill_meta["display_name"],
                "score": clamped,
                "gap": max_s - clamped,
                "top_tip": skill_meta["improvement_tips"][0],
            })

    overall_pct = round((total_earned / total_possible) * 100, 1) if total_possible else 0.0
    overall_band = _band_label(overall_pct)
    priority_gaps.sort(key=lambda x: x["gap"], reverse=True)

    return {
        "success": True,
        "student_name": student_name,
        "overall_score": total_earned,
        "overall_max": total_possible,
        "overall_percentage": overall_pct,
        "overall_band": overall_band,
        "skills": results,
        "priority_gaps": priority_gaps[:3],  # top 3 skills to work on
        "assessed_skills_count": len([r for r in results if r["score"] > 0]),
        "total_skills_count": len(SOFT_SKILLS),
    }


def list_soft_skill_categories() -> Dict[str, Any]:
    """Returns the list of assessable soft skill categories."""
    return {
        "success": True,
        "skills": [
            {
                "key": k,
                "display_name": v["display_name"],
                "description": v["description"],
                "placement_relevance": v["placement_relevance"],
            }
            for k, v in SOFT_SKILLS.items()
        ],
        "total": len(SOFT_SKILLS),
    }
