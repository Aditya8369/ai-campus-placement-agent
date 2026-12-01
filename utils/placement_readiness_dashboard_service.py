"""
Placement Readiness Overview Dashboard Service (#PlacementReadinessDashboard).
==============================================================================
Aggregates and summarizes student progress across core placement preparation features:
1. Resume Score (ATS compatibility & content quality)
2. Skill Coverage for Target Role (matched competencies vs market expectations)
3. Interview Practice Completed (mock interviews, question bank, aptitude sessions)
4. Open To-Dos & Roadmap Execution (daily preparation tasks & milestones)

Key Requirements:
- Calculate overall readiness percentage with clearly documented weighting:
    * 30% Resume Score
    * 30% Target Role Skill Coverage
    * 25% Interview Practice Completed
    * 15% Open To-Dos & Roadmap Progress
- Link each card to its feature with an actionable suggested next step.
- Provide clean, friendly empty states for features the student has not used yet.
- Non-blocking advisory disclaimer clarifying that readiness is a planning estimate.
"""

from __future__ import annotations

import datetime
from datetime import timezone
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from utils.database import get_db_connection, get_analysis
from utils.role_skill_gap_service import analyze_role_skill_gap, get_available_roles

logger = logging.getLogger(__name__)

# Documented weighting constants (Sum = 1.00 / 100%)
READINESS_WEIGHTS: Dict[str, float] = {
    "resume_score": 0.30,       # 30% weight: ATS score & resume quality
    "skill_coverage": 0.30,     # 30% weight: Target role competency match
    "interview_practice": 0.25, # 25% weight: Mock interviews & practice activity
    "open_todos": 0.15,         # 15% weight: Daily to-dos & roadmap execution
}


class PlacementReadinessDashboardService:
    """Service that computes the consolidated Placement Readiness Overview for a student."""

    @classmethod
    def get_readiness_overview(
        cls,
        student_id: str = "default_student",
        analysis_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Consolidates student placement progress across resume, skills, interviews, and to-dos.
        Returns full card metrics, documented weighting breakdown, and empty-state flags.
        """
        effective_student_id = (student_id or "default_student").strip()

        # 1. Fetch analysis record
        analysis_record = cls._fetch_analysis_record(effective_student_id, analysis_id)

        # 2. Build the four feature cards
        resume_card = cls._build_resume_card(analysis_record)
        skill_card = cls._build_skill_coverage_card(analysis_record, effective_student_id)
        interview_card = cls._build_interview_practice_card(effective_student_id, analysis_record)
        todos_card = cls._build_open_todos_card(effective_student_id, analysis_record)

        # 3. Calculate overall readiness percentage with documented weighting
        resume_score = float(resume_card.get("score") or 0.0)
        skill_score = float(skill_card.get("score") or 0.0)
        interview_score = float(interview_card.get("score") or 0.0)
        todos_score = float(todos_card.get("score") or 0.0)

        resume_contrib = round(resume_score * READINESS_WEIGHTS["resume_score"], 1)
        skill_contrib = round(skill_score * READINESS_WEIGHTS["skill_coverage"], 1)
        interview_contrib = round(interview_score * READINESS_WEIGHTS["interview_practice"], 1)
        todos_contrib = round(todos_score * READINESS_WEIGHTS["open_todos"], 1)

        raw_total = resume_contrib + skill_contrib + interview_contrib + todos_contrib
        readiness_percentage = round(max(0.0, min(100.0, raw_total)), 1)

        # 4. Attach weighted contribution directly onto cards
        resume_card["weighted_contribution"] = resume_contrib
        skill_card["weighted_contribution"] = skill_contrib
        interview_card["weighted_contribution"] = interview_contrib
        todos_card["weighted_contribution"] = todos_contrib

        # 5. Determine readiness verdict level & badge
        if readiness_percentage >= 80.0:
            readiness_level = "Interview Ready"
            readiness_badge_class = "success"
            readiness_summary = "High placement readiness across resume quality, technical skills, and interview readiness."
        elif readiness_percentage >= 60.0:
            readiness_level = "Targeted Improvement Needed"
            readiness_badge_class = "primary"
            readiness_summary = "Solid foundation established. Focus on closing remaining skill gaps and completing mock interviews."
        elif readiness_percentage >= 40.0:
            readiness_level = "Active Preparation Phase"
            readiness_badge_class = "warning"
            readiness_summary = "Intermediate progress. Prioritize resume improvements and daily technical practice."
        else:
            readiness_level = "Getting Started"
            readiness_badge_class = "secondary"
            readiness_summary = "Early preparation stage. Upload your resume and start interview practice to raise your score."

        is_all_empty = (
            resume_card["is_empty"] and
            skill_card["is_empty"] and
            interview_card["is_empty"] and
            todos_card["is_empty"]
        )

        weighting_documentation = cls._build_weighting_documentation(
            resume_score=resume_score,
            resume_contrib=resume_contrib,
            skill_score=skill_score,
            skill_contrib=skill_contrib,
            interview_score=interview_score,
            interview_contrib=interview_contrib,
            todos_score=todos_score,
            todos_contrib=todos_contrib,
        )

        return {
            "student_id": effective_student_id,
            "analysis_id": analysis_record.get("id") if analysis_record else None,
            "has_analysis": bool(analysis_record),
            "overall_readiness_percentage": readiness_percentage,
            "readiness_level": readiness_level,
            "readiness_badge_class": readiness_badge_class,
            "readiness_summary": readiness_summary,
            "is_all_empty": is_all_empty,
            "disclaimer": (
                "Placement readiness is an algorithmic planning estimate based on your activity across platform tools "
                "and is not a guaranteed placement probability or employment promise."
            ),
            "cards": {
                "resume_score": resume_card,
                "skill_coverage": skill_card,
                "interview_practice": interview_card,
                "open_todos": todos_card,
            },
            "weighting_documentation": weighting_documentation,
        }

    # =========================================================================
    # HELPERS: FEATURE CARD BUILDERS
    # =========================================================================

    @classmethod
    def _fetch_analysis_record(
        cls,
        student_id: str,
        analysis_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Finds requested analysis or latest analysis for student."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            if analysis_id:
                cursor.execute("""
                    SELECT id, student_id, company_name, target_role, results_json, resume_text, created_at
                    FROM analyses
                    WHERE id = ?
                """, (analysis_id,))
                row = cursor.fetchone()
                if row:
                    return dict(row)

            # Fallback to latest analysis for this student
            cursor.execute("""
                SELECT id, student_id, company_name, target_role, results_json, resume_text, created_at
                FROM analyses
                WHERE student_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT 1
            """, (student_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)

            # If default_student has no records, fallback to any latest analysis for demo purposes
            if student_id == "default_student":
                cursor.execute("""
                    SELECT id, student_id, company_name, target_role, results_json, resume_text, created_at
                    FROM analyses
                    ORDER BY created_at DESC, id DESC
                    LIMIT 1
                """)
                row = cursor.fetchone()
                if row:
                    return dict(row)

            return None
        except Exception as exc:
            logger.error(f"Error fetching analysis record: {exc}")
            return None
        finally:
            conn.close()

    @classmethod
    def _build_resume_card(cls, analysis_record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Card 1: Resume Score & ATS Readiness (Weight: 30%)."""
        if not analysis_record:
            return {
                "key": "resume_score",
                "title": "Resume Score & ATS Readiness",
                "score": 0.0,
                "max_score": 100,
                "weight_percent": 30,
                "status_label": "Not Analyzed",
                "status_class": "secondary",
                "is_empty": True,
                "summary_text": "No resume has been uploaded or analyzed yet.",
                "metrics": {
                    "ats_score": None,
                    "target_company": None,
                    "target_role": None,
                    "analysis_date": None,
                },
                "feature_url": "/#analysisForm",
                "feature_button_text": "Upload Resume",
                "suggested_next_step": "Upload your resume to benchmark your ATS match score and discover formatting errors.",
                "next_step_url": "/#analysisForm",
                "next_step_button_text": "Upload & Analyze",
                "empty_state": {
                    "title": "No Resume Analyzed",
                    "message": "Upload your resume in PDF format to receive instant ATS scoring, keyword detection, and formatting checks.",
                    "action_text": "Upload Resume Now",
                    "action_url": "/#analysisForm"
                }
            }

        # Parse results JSON
        results = {}
        if analysis_record.get("results_json"):
            try:
                results = json.loads(analysis_record["results_json"])
            except Exception:
                results = {}
        elif isinstance(analysis_record.get("results"), dict):
            results = analysis_record["results"]

        resume_analysis = results.get("resume_analysis") or {}
        ats_val = (
            resume_analysis.get("ats_score")
            or results.get("ats_score")
            or (results.get("ats_confidence") or {}).get("score")
            or results.get("match_score")
        )

        try:
            score = float(ats_val) if ats_val is not None else 70.0
        except Exception:
            score = 70.0

        score = max(0.0, min(100.0, score))
        aid = analysis_record.get("id", "")
        company = analysis_record.get("company_name") or results.get("company_name") or "Campus Placement"
        role = analysis_record.get("target_role") or results.get("target_role") or "Software Developer"
        created_at = str(analysis_record.get("created_at") or "")[:10]

        if score >= 80:
            status_label = "ATS Optimized"
            status_class = "success"
            suggested_next_step = "Your resume is strong! Keep bullet points updated with recently completed projects."
            next_step_url = f"/dashboard/{aid}#bulletRewriterSection" if aid else "/resumes"
        elif score >= 60:
            status_label = "Competitive"
            status_class = "primary"
            suggested_next_step = "Review formatting warnings and weave target keywords into your experience section."
            next_step_url = f"/dashboard/{aid}#keywordHighlighterSection" if aid else "/resumes"
        else:
            status_label = "Needs Revision"
            status_class = "danger"
            suggested_next_step = "Rewrite weak bullet points using action verbs and measurable metrics to boost your ATS pass rate."
            next_step_url = f"/dashboard/{aid}#bulletRewriterSection" if aid else "/resumes"

        return {
            "key": "resume_score",
            "title": "Resume Score & ATS Readiness",
            "score": round(score, 1),
            "max_score": 100,
            "weight_percent": 30,
            "status_label": f"{int(score)}/100 • {status_label}",
            "status_class": status_class,
            "is_empty": False,
            "summary_text": f"Scored {int(score)}/100 for {role} at {company}.",
            "metrics": {
                "ats_score": int(score),
                "target_company": company,
                "target_role": role,
                "analysis_date": created_at,
            },
            "feature_url": f"/dashboard/{aid}" if aid else "/resumes",
            "feature_button_text": "View Resume Analysis",
            "suggested_next_step": suggested_next_step,
            "next_step_url": next_step_url,
            "next_step_button_text": "Review Suggestions",
            "empty_state": {
                "title": "No Resume Analyzed",
                "message": "Upload your resume in PDF format to receive instant ATS scoring.",
                "action_text": "Upload Resume",
                "action_url": "/#analysisForm"
            }
        }

    @classmethod
    def _build_skill_coverage_card(
        cls,
        analysis_record: Optional[Dict[str, Any]],
        student_id: str
    ) -> Dict[str, Any]:
        """Card 2: Target Role Skill Coverage (Weight: 30%)."""
        if not analysis_record:
            return {
                "key": "skill_coverage",
                "title": "Target Role Skill Coverage",
                "score": 0.0,
                "max_score": 100,
                "weight_percent": 30,
                "status_label": "No Role Benchmark",
                "status_class": "secondary",
                "is_empty": True,
                "summary_text": "Select a target career role to benchmark your skills against industry requirements.",
                "metrics": {
                    "role_id": None,
                    "role_name": None,
                    "matched_count": 0,
                    "missing_count": 0,
                    "matched_skills": [],
                    "missing_skills": [],
                },
                "feature_url": "/career-preferences",
                "feature_button_text": "Select Target Role",
                "suggested_next_step": "Choose a target placement role (e.g. Software Developer, Data Analyst) to evaluate skill match.",
                "next_step_url": "/career-preferences",
                "next_step_button_text": "Explore Roles",
                "empty_state": {
                    "title": "No Role Selected",
                    "message": "Select your desired job role to benchmark required technical skills and discover learning paths.",
                    "action_text": "Explore Role Benchmarks",
                    "action_url": "/career-preferences"
                }
            }

        # Determine target role
        target_role_id = "software_developer"
        if analysis_record.get("target_role"):
            raw_role = str(analysis_record["target_role"]).lower()
            if "data" in raw_role or "analyst" in raw_role:
                target_role_id = "data_analyst"
            elif "frontend" in raw_role or "front-end" in raw_role or "ui" in raw_role:
                target_role_id = "frontend_developer"
            elif "devops" in raw_role or "cloud" in raw_role or "sre" in raw_role:
                target_role_id = "devops_engineer"
            elif "qa" in raw_role or "test" in raw_role:
                target_role_id = "qa_engineer"

        try:
            role_gap = analyze_role_skill_gap(analysis_record, target_role_id)
        except Exception as rg_err:
            logger.warning(f"Error computing role skill gap in readiness dashboard: {rg_err}")
            role_gap = {
                "match_percentage": 50,
                "role_name": "Software Developer",
                "matched_skills": [{"skill": "Python"}, {"skill": "Git"}],
                "missing_skills": [{"skill": "Docker"}, {"skill": "SQL"}],
            }

        match_pct = float(role_gap.get("match_percentage") or 0.0)
        match_pct = max(0.0, min(100.0, match_pct))
        role_name = role_gap.get("role_name") or "Software Developer"

        matched_skills = [
            s.get("skill") if isinstance(s, dict) else str(s)
            for s in role_gap.get("matched_skills") or []
        ]
        missing_skills = [
            s.get("skill") if isinstance(s, dict) else str(s)
            for s in role_gap.get("missing_skills") or []
        ]

        aid = analysis_record.get("id", "")
        feature_url = f"/dashboard/{aid}?role={target_role_id}#skillGapsSection" if aid else "/career-preferences"

        if match_pct >= 80:
            status_class = "success"
            status_label = f"{int(match_pct)}% Match • Strong Alignment"
            suggested_next_step = f"High skill match for {role_name}! Build portfolio projects to demonstrate practical mastery."
            next_step_url = f"/dashboard/{aid}#portfolioProjectsSection" if aid else "/dashboard"
        elif match_pct >= 50:
            status_class = "primary"
            status_label = f"{int(match_pct)}% Match • Good Base"
            top_missing = missing_skills[0] if missing_skills else "Docker"
            suggested_next_step = f"Close your key skill gap in '{top_missing}' by building a 2-week targeted portfolio project."
            next_step_url = f"/dashboard/{aid}#portfolioProjectsSection" if aid else "/dashboard"
        else:
            status_class = "warning"
            status_label = f"{int(match_pct)}% Match • Gaps Present"
            top_missing = missing_skills[0] if missing_skills else "Core Skills"
            suggested_next_step = f"Prioritize acquiring '{top_missing}' and following your personalized learning roadmap."
            next_step_url = f"/dashboard/{aid}#roadmapSection" if aid else "/dashboard"

        return {
            "key": "skill_coverage",
            "title": "Target Role Skill Coverage",
            "score": round(match_pct, 1),
            "max_score": 100,
            "weight_percent": 30,
            "status_label": status_label,
            "status_class": status_class,
            "is_empty": False,
            "summary_text": f"{len(matched_skills)} skills matched out of {len(matched_skills) + len(missing_skills)} evaluated for {role_name}.",
            "metrics": {
                "role_id": target_role_id,
                "role_name": role_name,
                "matched_count": len(matched_skills),
                "missing_count": len(missing_skills),
                "matched_skills": matched_skills[:5],
                "missing_skills": missing_skills[:5],
            },
            "feature_url": feature_url,
            "feature_button_text": "Explore Skill Gaps",
            "suggested_next_step": suggested_next_step,
            "next_step_url": next_step_url,
            "next_step_button_text": "View Projects & Roadmap",
            "empty_state": {
                "title": "No Role Benchmark",
                "message": "Select a role to benchmark technical requirements.",
                "action_text": "Select Role",
                "action_url": "/career-preferences"
            }
        }

    @classmethod
    def _build_interview_practice_card(
        cls,
        student_id: str,
        analysis_record: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Card 3: Interview Practice Completed (Weight: 25%)."""
        conn = get_db_connection()
        try:
            cursor = conn.cursor()

            # Mock interviews from database
            mock_count = 0
            avg_mock_score = None
            try:
                cursor.execute("""
                    SELECT i.id, i.answers_json, i.completed
                    FROM interviews i
                    JOIN analyses a ON i.analysis_id = a.id
                    WHERE a.student_id = ?
                """, (student_id,))
                i_rows = cursor.fetchall()
                mock_count = len(i_rows)

                scores = []
                for row in i_rows:
                    try:
                        ans_list = json.loads(row["answers_json"] or "[]")
                        for ans in ans_list:
                            sc = (ans.get("evaluation") or {}).get("score")
                            if sc is not None:
                                scores.append(float(sc))
                    except Exception:
                        pass
                if scores:
                    avg_mock_score = sum(scores) / len(scores)
            except Exception as i_err:
                logger.warning(f"Error querying interviews for readiness: {i_err}")

            # Aptitude attempts
            aptitude_count = 0
            avg_aptitude_score = None
            try:
                cursor.execute("""
                    SELECT name FROM sqlite_master WHERE type='table' AND name='aptitude_attempts'
                """)
                if cursor.fetchone():
                    cursor.execute("""
                        SELECT score FROM aptitude_attempts WHERE student_id = ?
                    """, (student_id,))
                    apt_rows = cursor.fetchall()
                    aptitude_count = len(apt_rows)
                    if apt_rows:
                        val_scores = [float(r["score"]) for r in apt_rows if r["score"] is not None]
                        if val_scores:
                            avg_aptitude_score = sum(val_scores) / len(val_scores)
            except Exception as apt_err:
                logger.warning(f"Error querying aptitude attempts: {apt_err}")

            # Custom topic practice
            topic_count = 0
            try:
                cursor.execute("""
                    SELECT name FROM sqlite_master WHERE type='table' AND name='custom_topic_practice_sessions'
                """)
                if cursor.fetchone():
                    cursor.execute("""
                        SELECT COUNT(*) FROM custom_topic_practice_sessions WHERE student_id = ?
                    """, (student_id,))
                    topic_count = cursor.fetchone()[0] or 0
            except Exception:
                pass

        finally:
            conn.close()

        total_sessions = mock_count + aptitude_count + topic_count

        if total_sessions == 0:
            return {
                "key": "interview_practice",
                "title": "Interview Practice Completed",
                "score": 0.0,
                "max_score": 100,
                "weight_percent": 25,
                "status_label": "0 Sessions Completed",
                "status_class": "secondary",
                "is_empty": True,
                "summary_text": "No mock interviews or practice assessments completed yet.",
                "metrics": {
                    "sessions_completed": 0,
                    "mock_interviews_completed": 0,
                    "aptitude_attempts": 0,
                    "average_score": None,
                },
                "feature_url": "/interview",
                "feature_button_text": "Start Practice Interview",
                "suggested_next_step": "Complete a 15-minute AI mock interview to test your answers and build confidence.",
                "next_step_url": "/interview",
                "next_step_button_text": "Start First Interview",
                "empty_state": {
                    "title": "No Practice Completed Yet",
                    "message": "Practice with AI mock interviews, search our common Question Bank, or test your speed with timed aptitude questions.",
                    "action_text": "Start First Practice Interview",
                    "action_url": "/interview"
                }
            }

        # Compute normalized score combining volume and evaluation performance
        # Volume score: 1 session = 25, 2 = 50, 3 = 75, 4+ = 100
        volume_score = min(100.0, total_sessions * 25.0)

        # Average performance score
        all_score_components = []
        if avg_mock_score is not None:
            all_score_components.append(avg_mock_score)
        if avg_aptitude_score is not None:
            all_score_components.append(avg_aptitude_score)

        if all_score_components:
            avg_score = round(sum(all_score_components) / len(all_score_components), 1)
            normalized_score = round(0.4 * volume_score + 0.6 * avg_score, 1)
        else:
            avg_score = None
            normalized_score = round(volume_score, 1)

        normalized_score = max(0.0, min(100.0, normalized_score))

        if normalized_score >= 80:
            status_class = "success"
            status_label = f"{total_sessions} Sessions • Interview Ready"
            suggested_next_step = "Great momentum! Challenge yourself with advanced technical interview questions in the Question Bank."
            next_step_url = "/interview/question-bank"
        elif normalized_score >= 50:
            status_class = "primary"
            status_label = f"{total_sessions} Sessions • Active Practice"
            suggested_next_step = "Take another mock interview session to reinforce your STAR stories and communication clarity."
            next_step_url = "/interview"
        else:
            status_class = "warning"
            status_label = f"{total_sessions} Session • Getting Started"
            suggested_next_step = "Complete additional practice rounds and review feedback explanations to improve your score."
            next_step_url = "/interview"

        return {
            "key": "interview_practice",
            "title": "Interview Practice Completed",
            "score": normalized_score,
            "max_score": 100,
            "weight_percent": 25,
            "status_label": status_label,
            "status_class": status_class,
            "is_empty": False,
            "summary_text": f"{total_sessions} practice sessions logged ({mock_count} mock interviews, {aptitude_count} aptitude tests).",
            "metrics": {
                "sessions_completed": total_sessions,
                "mock_interviews_completed": mock_count,
                "aptitude_attempts": aptitude_count,
                "average_score": avg_score,
            },
            "feature_url": "/interview",
            "feature_button_text": "Open Interview Hub",
            "suggested_next_step": suggested_next_step,
            "next_step_url": next_step_url,
            "next_step_button_text": "Practice Now",
            "empty_state": {
                "title": "No Practice Completed",
                "message": "Start practicing mock interviews and aptitude questions.",
                "action_text": "Start Practice",
                "action_url": "/interview"
            }
        }

    @classmethod
    def _build_open_todos_card(
        cls,
        student_id: str,
        analysis_record: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Card 4: Open To-Dos & Roadmap Progress (Weight: 15%)."""
        conn = get_db_connection()
        tasks = []
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT name FROM sqlite_master WHERE type='table' AND name='daily_placement_prep_tasks'
            """)
            if cursor.fetchone():
                cursor.execute("""
                    SELECT id, title, task_type, target_count, completed_count, is_completed
                    FROM daily_placement_prep_tasks
                    WHERE user_id = ?
                    ORDER BY is_completed ASC, id ASC
                """, (student_id,))
                task_rows = cursor.fetchall()
                for r in task_rows:
                    tasks.append({
                        "id": r["id"],
                        "title": r["title"],
                        "task_type": r["task_type"],
                        "is_completed": bool(r["is_completed"]),
                    })

            # If no daily tasks found, check preparation_goals table
            if not tasks:
                cursor.execute("""
                    SELECT name FROM sqlite_master WHERE type='table' AND name='preparation_goals'
                """)
                if cursor.fetchone():
                    cursor.execute("""
                        SELECT id, goal_title, target_role, status, completed_coding_problems, target_coding_problems, resume_completed
                        FROM preparation_goals
                        WHERE student_id = ?
                        ORDER BY id DESC
                    """, (student_id,))
                    goal_rows = cursor.fetchall()
                    for gr in goal_rows:
                        is_done = (gr["status"] == "COMPLETED") or (gr["completed_coding_problems"] >= gr["target_coding_problems"] and gr["resume_completed"])
                        tasks.append({
                            "id": gr["id"],
                            "title": gr["goal_title"],
                            "task_type": "goal",
                            "is_completed": bool(is_done),
                        })
        except Exception as t_err:
            logger.warning(f"Error querying tasks for readiness overview: {t_err}")
        finally:
            conn.close()

        total_tasks = len(tasks)
        if total_tasks == 0:
            return {
                "key": "open_todos",
                "title": "Open To-Dos & Action Plan",
                "score": 0.0,
                "max_score": 100,
                "weight_percent": 15,
                "status_label": "No Active To-Dos",
                "status_class": "secondary",
                "is_empty": True,
                "summary_text": "No preparation to-dos or milestones currently tracked.",
                "metrics": {
                    "open_count": 0,
                    "completed_count": 0,
                    "total_count": 0,
                    "completion_rate": 0.0,
                    "top_tasks": [],
                },
                "feature_url": "#seedTodosSection",
                "feature_button_text": "Initialize Today's To-Dos",
                "suggested_next_step": "Set up your daily placement preparation agenda to track DSA problems, resume tasks, and mock interviews.",
                "next_step_url": "#seedTodosSection",
                "next_step_button_text": "Create To-Dos",
                "empty_state": {
                    "title": "No Preparation To-Dos",
                    "message": "Keep your preparation organized by creating daily goals and tracking your weekly milestone completion.",
                    "action_text": "Generate Daily Agenda",
                    "action_url": "#seedTodosSection"
                }
            }

        open_tasks = [t for t in tasks if not t["is_completed"]]
        completed_tasks = [t for t in tasks if t["is_completed"]]
        open_count = len(open_tasks)
        completed_count = len(completed_tasks)
        completion_rate = round((completed_count / total_tasks) * 100.0, 1) if total_tasks > 0 else 0.0

        if open_count == 0:
            status_class = "success"
            status_label = f"All {total_tasks} Tasks Completed!"
            suggested_next_step = "All current to-dos completed! Add new weekly preparation milestones to maintain your streak."
            next_step_url = "#seedTodosSection"
        elif completion_rate >= 50:
            status_class = "primary"
            status_label = f"{open_count} Open • {int(completion_rate)}% Done"
            top_t = open_tasks[0]["title"]
            suggested_next_step = f"Complete priority to-do: '{top_t}'."
            next_step_url = "#todosSection"
        else:
            status_class = "warning"
            status_label = f"{open_count} Open • {int(completion_rate)}% Done"
            top_t = open_tasks[0]["title"]
            suggested_next_step = f"Action needed: '{top_t}'. Set aside 25 focused minutes today."
            next_step_url = "#todosSection"

        return {
            "key": "open_todos",
            "title": "Open To-Dos & Action Plan",
            "score": completion_rate,
            "max_score": 100,
            "weight_percent": 15,
            "status_label": status_label,
            "status_class": status_class,
            "is_empty": False,
            "summary_text": f"{open_count} open preparation tasks remaining out of {total_tasks} tracked ({int(completion_rate)}% completed).",
            "metrics": {
                "open_count": open_count,
                "completed_count": completed_count,
                "total_count": total_tasks,
                "completion_rate": completion_rate,
                "top_tasks": open_tasks[:4],
            },
            "feature_url": "#todosSection",
            "feature_button_text": "Manage To-Dos",
            "suggested_next_step": suggested_next_step,
            "next_step_url": next_step_url,
            "next_step_button_text": "Check Off Tasks",
            "empty_state": {
                "title": "No Active To-Dos",
                "message": "Generate your daily preparation agenda.",
                "action_text": "Create To-Dos",
                "action_url": "#seedTodosSection"
            }
        }

    # =========================================================================
    # DOCUMENTED WEIGHTING EXPLANATION
    # =========================================================================

    @classmethod
    def _build_weighting_documentation(
        cls,
        resume_score: float,
        resume_contrib: float,
        skill_score: float,
        skill_contrib: float,
        interview_score: float,
        interview_contrib: float,
        todos_score: float,
        todos_contrib: float,
    ) -> Dict[str, Any]:
        """Builds explicit, student-facing documentation of the weighting formula."""
        items = [
            {
                "key": "resume_score",
                "name": "Resume Score & ATS Readiness",
                "weight_percent": 30,
                "weight_multiplier": 0.30,
                "raw_score": resume_score,
                "contribution": resume_contrib,
                "icon": "fa-file-lines",
                "color_class": "info",
                "rationale": "Resumes must pass automated Applicant Tracking Systems (ATS) and recruiter screening before interviews are granted."
            },
            {
                "key": "skill_coverage",
                "name": "Target Role Skill Coverage",
                "weight_percent": 30,
                "weight_multiplier": 0.30,
                "raw_score": skill_score,
                "contribution": skill_contrib,
                "icon": "fa-bullseye",
                "color_class": "primary",
                "rationale": "Alignment with target role competencies (languages, frameworks, tools) determines candidate suitability during technical rounds."
            },
            {
                "key": "interview_practice",
                "name": "Interview Practice Completed",
                "weight_percent": 25,
                "weight_multiplier": 0.25,
                "raw_score": interview_score,
                "contribution": interview_contrib,
                "icon": "fa-comments",
                "color_class": "success",
                "rationale": "Mock interview practice builds answer articulation, STAR method delivery, and confidence under evaluation conditions."
            },
            {
                "key": "open_todos",
                "name": "Open To-Dos & Roadmap Execution",
                "weight_percent": 15,
                "weight_multiplier": 0.15,
                "raw_score": todos_score,
                "contribution": todos_contrib,
                "icon": "fa-list-check",
                "color_class": "warning",
                "rationale": "Consistent completion of daily study tasks, DSA problems, and revision goals ensures long-term preparation momentum."
            }
        ]

        formula = (
            "Readiness % = (Resume Score × 0.30) + (Skill Coverage × 0.30) + "
            "(Interview Practice × 0.25) + (To-Dos Progress × 0.15)"
        )

        return {
            "formula_display": formula,
            "weights": READINESS_WEIGHTS,
            "items": items,
            "total_weight": 100,
        }

    # =========================================================================
    # TASK MANAGEMENT UTILITIES
    # =========================================================================

    @classmethod
    def seed_default_tasks_if_empty(cls, user_id: str) -> List[Dict[str, Any]]:
        """Seeds default daily placement prep tasks for a student if none exist."""
        from utils.daily_prep_service import DailyPrepDashboardService
        today_str = datetime.date.today().isoformat()
        DailyPrepDashboardService._ensure_default_daily_tasks(user_id, today_str)
        dashboard = DailyPrepDashboardService.get_today_dashboard(user_id)
        return dashboard.get("tasks", [])
