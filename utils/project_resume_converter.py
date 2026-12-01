"""
Project Showcase-to-Resume Converter Subsystem (utils/project_resume_converter.py)
==================================================================================
Converts raw project details, README text, or GitHub portfolio data into concise,
action-verb-driven resume achievement bullet points adhering to XYZ format
(Accomplished [X], as measured by [Y], by doing [Z]). Allows students to review,
edit, and approve individual generated bullets before persisting. (Issue #819)
"""

import re
from typing import Dict, Any, List, Optional


def convert_project_to_resume_bullets(
    project_title: str,
    raw_description: str,
    tech_stack: Optional[List[str]] = None,
    metrics: Optional[str] = None,
    role: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyzes project facts and generates structured resume bullets with review status.
    """
    if not project_title or not raw_description:
        return {"success": False, "error": "project_title and raw_description are required"}

    tech_list = tech_stack or []
    tech_str = ", ".join(tech_list) if tech_list else "modern web technologies"

    # Clean description into sentences
    sentences = [s.strip() for s in re.split(r"[.\n\r]+", raw_description) if len(s.strip()) > 15]

    bullets: List[Dict[str, Any]] = []

    # Bullet 1: Core development & architectural accomplishment
    metric_part = f", improving performance by {metrics}" if metrics else ", reducing latency and load times"
    b1_text = (
        f"Architected and deployed {project_title} utilizing {tech_str}{metric_part}, "
        f"supporting responsive user interactions."
    )
    bullets.append({
        "id": "b_1",
        "category": "Architecture & Delivery",
        "draft_bullet": b1_text,
        "action_verb": "Architected",
        "is_approved": False,
    })

    # Bullet 2: Feature / workflow specifics extracted from description
    feature_highlight = sentences[0] if sentences else "implemented robust backend services and REST APIs"
    b2_text = (
        f"Developed core platform capabilities including {feature_highlight.lower()} "
        f"with modular code structure and automated validation."
    )
    bullets.append({
        "id": "b_2",
        "category": "Feature Engineering",
        "draft_bullet": b2_text,
        "action_verb": "Developed",
        "is_approved": False,
    })

    # Bullet 3: Quality, Testing, or Deployment pipeline
    b3_text = (
        f"Integrated end-to-end testing, error logging, and CI/CD workflows, "
        f"ensuring zero regression errors and high system reliability."
    )
    bullets.append({
        "id": "b_3",
        "category": "Reliability & DevOps",
        "draft_bullet": b3_text,
        "action_verb": "Integrated",
        "is_approved": False,
    })

    return {
        "success": True,
        "project_title": project_title,
        "original_facts": {
            "tech_stack": tech_list,
            "metrics": metrics,
            "role": role or "Lead Developer",
            "sentence_count": len(sentences),
        },
        "bullets": bullets,
        "total_bullets": len(bullets),
        "guidance": "Review and tweak metrics in draft bullets before saving to your master resume.",
    }


def approve_project_resume_bullet(
    bullets: List[Dict[str, Any]],
    bullet_id: str,
    customized_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Approve or update a specific generated bullet point.
    """
    found = False
    for b in bullets:
        if b.get("id") == bullet_id:
            found = True
            b["is_approved"] = True
            if customized_text:
                b["draft_bullet"] = customized_text.strip()
            break

    if not found:
        return {"success": False, "error": f"Bullet id '{bullet_id}' not found"}

    return {
        "success": True,
        "bullets": bullets,
        "approved_count": len([b for b in bullets if b.get("is_approved")]),
    }
