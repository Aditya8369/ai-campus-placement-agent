"""
Application Document Checklist Subsystem (utils/application_document_checklist.py)
==================================================================================
Manages drive application document requirements (e.g. 10th/12th marksheets, semester
grade cards, bona fide letters, government IDs, NOC, and resumes), tracks student
readiness status, and verifies completion before drive submission deadlines (Issue #803).
"""

from typing import Dict, Any, List, Optional

STANDARD_DRIVE_DOCUMENTS = [
    {
        "id": "resume_pdf",
        "title": "Updated Resume (PDF)",
        "required": True,
        "description": "Latest 1-page professional resume tailored for the role.",
    },
    {
        "id": "marksheets_10_12",
        "title": "10th & 12th Grade Marksheets",
        "required": True,
        "description": "Scanned copies or photocopies of secondary and higher secondary certificates.",
    },
    {
        "id": "college_grade_cards",
        "title": "Semester Grade Cards / Transcripts",
        "required": True,
        "description": "Consolidated or all semester grade sheets up to current semester.",
    },
    {
        "id": "govt_photo_id",
        "title": "Government Photo ID",
        "required": True,
        "description": "Aadhaar Card, Passport, or PAN Card for identity verification.",
    },
    {
        "id": "passport_photos",
        "title": "Passport Size Photographs",
        "required": True,
        "description": "Formal color photographs with light background.",
    },
    {
        "id": "college_bonafide_noc",
        "title": "College ID / Bonafide NOC",
        "required": False,
        "description": "College issued student ID and No Objection Certificate if required.",
    },
    {
        "id": "project_certifications",
        "title": "Certificates of Internship / Courses",
        "required": False,
        "description": "Verified certificates for internships and online course achievements.",
    },
]


def build_application_document_checklist(
    completed_doc_ids: Optional[List[str]] = None,
    company_name: str = "",
    role_title: str = "",
) -> Dict[str, Any]:
    """
    Builds the personalized document checklist with completion status and readiness score.
    """
    completed_set = set(completed_doc_ids or [])
    checklist = []
    total_required = 0
    completed_required = 0

    for doc in STANDARD_DRIVE_DOCUMENTS:
        is_done = doc["id"] in completed_set
        if doc["required"]:
            total_required += 1
            if is_done:
                completed_required += 1

        checklist.append({
            "id": doc["id"],
            "title": doc["title"],
            "required": doc["required"],
            "description": doc["description"],
            "status": "Ready" if is_done else "Pending",
            "is_completed": is_done,
        })

    completion_percentage = round((completed_required / max(1, total_required)) * 100, 1)
    is_ready_for_drive = (completed_required == total_required)

    return {
        "success": True,
        "company_name": company_name,
        "role_title": role_title,
        "is_ready_for_drive": is_ready_for_drive,
        "total_documents": len(checklist),
        "total_required": total_required,
        "completed_required": completed_required,
        "completion_percentage": completion_percentage,
        "checklist": checklist,
        "missing_required_documents": [d["title"] for d in checklist if d["required"] and not d["is_completed"]],
    }
