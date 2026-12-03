"""
Placement Drive Matching & Eligibility Explanation Subsystem (utils/drive_matching_explanation.py)
==================================================================================================
Compares candidate profile attributes (CGPA, branch/major, active backlogs, skills) against
campus placement drive criteria to produce an itemized eligibility breakdown and matching explanation (Issue #802).
"""

from typing import Dict, Any, List, Optional


def explain_drive_match(
    candidate_profile: Dict[str, Any],
    drive_criteria: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Evaluates candidate eligibility against placement drive criteria:
    - CGPA cutoff.
    - Branch / Discipline eligibility.
    - Active backlogs restriction.
    - Required skill match percentage.
    - Overall match status ('Eligible', 'Partially Eligible', 'Ineligible') and clear explanation.
    """
    reasons: List[Dict[str, Any]] = []
    is_eligible = True

    # 1. CGPA Cutoff
    cand_cgpa = float(candidate_profile.get("cgpa") or candidate_profile.get("gpa") or 0.0)
    min_cgpa = float(drive_criteria.get("min_cgpa") or drive_criteria.get("cutoff_cgpa") or 0.0)

    if min_cgpa > 0:
        cgpa_passed = cand_cgpa >= min_cgpa
        if not cgpa_passed:
            is_eligible = False
        reasons.append({
            "criteria": "CGPA Cutoff",
            "required": f">= {min_cgpa}",
            "candidate_value": f"{cand_cgpa}",
            "passed": cgpa_passed,
            "explanation": (
                f"Candidate CGPA of {cand_cgpa} meets the minimum requirement of {min_cgpa}."
                if cgpa_passed
                else f"Candidate CGPA of {cand_cgpa} falls below the drive cutoff of {min_cgpa}."
            ),
        })

    # 2. Branch / Department Eligibility
    cand_branch = str(candidate_profile.get("branch") or candidate_profile.get("department") or "").strip().lower()
    allowed_branches = [str(b).strip().lower() for b in drive_criteria.get("eligible_branches", [])]

    if allowed_branches:
        branch_passed = (cand_branch in allowed_branches) or ("all" in allowed_branches)
        if not branch_passed:
            is_eligible = False
        reasons.append({
            "criteria": "Branch / Discipline",
            "required": ", ".join(drive_criteria.get("eligible_branches", [])),
            "candidate_value": candidate_profile.get("branch", "Not Specified"),
            "passed": branch_passed,
            "explanation": (
                f"Candidate's discipline ({candidate_profile.get('branch')}) is eligible for this drive."
                if branch_passed
                else f"Candidate's discipline ({candidate_profile.get('branch')}) is not listed in eligible branches."
            ),
        })

    # 3. Active Backlog Policy
    cand_backlogs = int(candidate_profile.get("active_backlogs", 0))
    max_backlogs = int(drive_criteria.get("max_active_backlogs", 0))

    backlogs_passed = cand_backlogs <= max_backlogs
    if not backlogs_passed:
        is_eligible = False
    reasons.append({
        "criteria": "Active Backlogs Policy",
        "required": f"<= {max_backlogs} active backlogs",
        "candidate_value": f"{cand_backlogs}",
        "passed": backlogs_passed,
        "explanation": (
            f"Candidate satisfies backlogs policy ({cand_backlogs} backlogs)."
            if backlogs_passed
            else f"Candidate exceeds allowable backlogs ({cand_backlogs} active backlogs vs {max_backlogs} allowed)."
        ),
    })

    # 4. Required Skill Matches
    cand_skills = {str(s).strip().lower() for s in candidate_profile.get("skills", [])}
    required_skills = drive_criteria.get("required_skills", [])

    matched_skills = []
    missing_skills = []
    for s in required_skills:
        if str(s).strip().lower() in cand_skills:
            matched_skills.append(s)
        else:
            missing_skills.append(s)

    skill_ratio = (len(matched_skills) / len(required_skills)) if required_skills else 1.0
    skill_passed = skill_ratio >= 0.5

    reasons.append({
        "criteria": "Core Skill Competency",
        "required": f"Match on key required skills ({len(required_skills)} total)",
        "candidate_value": f"{len(matched_skills)} matched, {len(missing_skills)} missing",
        "passed": skill_passed,
        "explanation": (
            f"Candidate matches {len(matched_skills)} of {len(required_skills)} required skills."
            if skill_passed
            else f"Candidate only matches {len(matched_skills)} of {len(required_skills)} required skills. Need at least 50% match."
        ),
    })

    # Overall Status Classification
    if is_eligible and skill_passed:
        status = "Eligible"
        summary_verdict = "You satisfy all criteria and have strong skill alignment for this placement drive."
    elif is_eligible and not skill_passed:
        status = "Partially Eligible"
        summary_verdict = "You meet administrative eligibility (CGPA, Branch, Backlogs), but need to acquire required technical skills."
    else:
        status = "Ineligible"
        summary_verdict = "You currently do not meet the minimum administrative eligibility criteria for this drive."

    return {
        "company_name": drive_criteria.get("company_name", "Drive Company"),
        "role_title": drive_criteria.get("role_title", "Campus Role"),
        "status": status,
        "is_eligible": is_eligible,
        "summary_verdict": summary_verdict,
        "criteria_breakdown": reasons,
        "skills_summary": {
            "matched_skills": matched_skills,
            "missing_skills": missing_skills,
            "match_percentage": round(skill_ratio * 100, 1),
        },
    }
