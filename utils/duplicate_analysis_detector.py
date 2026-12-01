"""
Duplicate Analysis Detection & Content Hashing Subsystem (utils/duplicate_analysis_detector.py)
=============================================================================================
Calculates cryptographic content fingerprints for submitted resumes and job descriptions,
detects identical prior submissions by the user, and prevents redundant Gemini API calls (Issue #797).
"""

import hashlib
import logging
from typing import Dict, Any, Optional, Tuple
from db.connection import get_connection

logger = logging.getLogger(__name__)


def compute_analysis_content_hash(
    resume_text: str,
    job_description: str,
    target_company: str = "",
    target_role: str = "",
) -> str:
    """
    Computes a deterministic SHA-256 hash from normalized submission text inputs.
    Normalizes whitespace and casing to prevent trivial hash misses.
    """
    norm_resume = " ".join((resume_text or "").strip().lower().split())
    norm_jd = " ".join((job_description or "").strip().lower().split())
    norm_comp = (target_company or "").strip().lower()
    norm_role = (target_role or "").strip().lower()

    payload = f"{norm_resume}|{norm_jd}|{norm_comp}|{norm_role}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def find_existing_duplicate_analysis(
    student_id: str,
    resume_text: str,
    job_description: str,
    target_company: str = "",
    target_role: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Queries the database to check if the student has already performed an identical analysis.
    Returns the existing report record if found.
    """
    if not student_id or not resume_text:
        return None

    target_hash = compute_analysis_content_hash(
        resume_text=resume_text,
        job_description=job_description,
        target_company=target_company,
        target_role=target_role,
    )

    query = """
        SELECT id, student_id, target_role, target_company, created_at,
               ats_score, readiness_score, resume_text, job_description
        FROM analyses
        WHERE student_id = ?
        ORDER BY created_at DESC
        LIMIT 50
    """

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (student_id,))
            rows = cursor.fetchall()
            for r in rows:
                existing_resume = r["resume_text"] or ""
                existing_jd = r["job_description"] or ""
                existing_company = r["target_company"] or ""
                existing_role = r["target_role"] or ""

                existing_hash = compute_analysis_content_hash(
                    resume_text=existing_resume,
                    job_description=existing_jd,
                    target_company=existing_company,
                    target_role=existing_role,
                )
                if existing_hash == target_hash:
                    return {
                        "id": r["id"],
                        "student_id": r["student_id"],
                        "target_role": r["target_role"],
                        "target_company": r["target_company"],
                        "created_at": r["created_at"],
                        "ats_score": r["ats_score"],
                        "readiness_score": r["readiness_score"],
                        "hash": existing_hash,
                    }
    except Exception as e:
        logger.warning(f"Error querying duplicate analysis: {e}")

    return None


def check_for_duplicate_submission(
    student_id: str,
    resume_text: str,
    job_description: str,
    target_company: str = "",
    target_role: str = "",
) -> Dict[str, Any]:
    """
    Evaluates submission for duplication and returns recommendation and existing report link.
    """
    content_hash = compute_analysis_content_hash(
        resume_text=resume_text,
        job_description=job_description,
        target_company=target_company,
        target_role=target_role,
    )

    duplicate = find_existing_duplicate_analysis(
        student_id=student_id,
        resume_text=resume_text,
        job_description=job_description,
        target_company=target_company,
        target_role=target_role,
    )

    if duplicate:
        return {
            "is_duplicate": True,
            "content_hash": content_hash,
            "existing_analysis_id": duplicate["id"],
            "existing_created_at": duplicate["created_at"],
            "existing_ats_score": duplicate["ats_score"],
            "message": (
                f"You previously completed an identical analysis on {duplicate['created_at']} "
                f"(Analysis ID: {duplicate['id']}, ATS Score: {duplicate['ats_score']}). You can view the existing report directly "
                f"or proceed to generate a fresh evaluation."
            ),

            "report_url": f"/report/{duplicate['id']}",
        }

    return {
        "is_duplicate": False,
        "content_hash": content_hash,
        "existing_analysis_id": None,
        "message": "Unique submission verified.",
    }
