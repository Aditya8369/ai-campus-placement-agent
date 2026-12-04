"""
Archived Report Comparison Subsystem (utils/archived_report_comparer.py)
========================================================================
Compares two archived reports over time, tracking changes in ATS scores,
skill gaps (newly added vs resolved skills), resume sections (newly introduced,
modified, or removed), and interview feedback progression (Issue #823).
"""

from typing import Dict, Any, List, Optional


def compare_archived_reports(
    older_report: Dict[str, Any],
    newer_report: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Diffs two historic reports and labels score trajectory, skill delta,
    and section-level modifications.
    """
    if not older_report or not newer_report:
        return {"success": False, "error": "Both older_report and newer_report are required"}

    # 1. ATS Score delta
    old_score = int(older_report.get("ats_score", 0))
    new_score = int(newer_report.get("ats_score", 0))
    score_delta = new_score - old_score

    trajectory = "Improved" if score_delta > 0 else ("Regressed" if score_delta < 0 else "Unchanged")

    # 2. Skill gaps diff
    old_skills = set(older_report.get("missing_skills", []))
    new_skills = set(newer_report.get("missing_skills", []))

    resolved_skills = sorted(list(old_skills - new_skills))
    newly_missing_skills = sorted(list(new_skills - old_skills))
    persistent_gaps = sorted(list(old_skills & new_skills))

    # 3. Section changes diff
    old_sections = {s.get("name"): s.get("content", "") for s in older_report.get("sections", [])}
    new_sections = {s.get("name"): s.get("content", "") for s in newer_report.get("sections", [])}

    section_diffs = []
    all_sec_names = sorted(list(set(old_sections.keys()) | set(new_sections.keys())))

    for name in all_sec_names:
        if name not in old_sections:
            section_diffs.append({
                "section": name,
                "status": "Newly Introduced",
                "summary": "This section was absent in the earlier report.",
            })
        elif name not in new_sections:
            section_diffs.append({
                "section": name,
                "status": "Removed / Deleted",
                "summary": "This section was present previously but removed in the current revision.",
            })
        elif old_sections[name].strip() != new_sections[name].strip():
            section_diffs.append({
                "section": name,
                "status": "Modified",
                "summary": "Content updated between revisions.",
            })
        else:
            section_diffs.append({
                "section": name,
                "status": "Unchanged",
                "summary": "Content matches identically.",
            })

    # 4. Interview feedback comparison
    old_fb = older_report.get("interview_feedback", {})
    new_fb = newer_report.get("interview_feedback", {})
    feedback_comparison = {
        "older_evaluation": old_fb.get("verdict", "No prior record"),
        "newer_evaluation": new_fb.get("verdict", "No current record"),
        "key_takeaway": (
            f"ATS score shifted by {score_delta:+d} points with {len(resolved_skills)} skill gaps resolved."
        ),
    }

    return {
        "success": True,
        "comparison_metadata": {
            "older_report_id": older_report.get("id", "old"),
            "newer_report_id": newer_report.get("id", "new"),
            "older_date": older_report.get("date", "Earlier"),
            "newer_date": newer_report.get("date", "Recent"),
        },
        "score_comparison": {
            "older_score": old_score,
            "newer_score": new_score,
            "delta": score_delta,
            "trajectory": trajectory,
        },
        "skills_delta": {
            "resolved_skills": resolved_skills,
            "newly_missing_skills": newly_missing_skills,
            "persistent_gaps": persistent_gaps,
        },
        "section_changes": section_diffs,
        "interview_feedback_comparison": feedback_comparison,
    }
