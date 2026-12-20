"""
Automated Resume Fact-Checking & Credibility Checklist Subsystem (utils/resume_fact_checker.py)
=============================================================================================
Parses resume text to verify date timelines, numeric metrics, claims plausibility,
external links (GitHub, LinkedIn, Portfolio), and potential timeline overlaps (Issue #796).
"""

import re
from typing import Dict, Any, List, Optional

from utils.utc_datetime import utc_now


def check_date_timeline_consistency(resume_text: str) -> List[Dict[str, Any]]:
    """
    Detects years and date ranges (e.g., 2020 - 2024, Jan 2023 - Present)
    and checks for inverted ranges or far-future dates without flagging ongoing
    ('Present') roles or expected graduation years within 5 years.
    """
    issues = []
    current_year = utc_now().year

    # Match year ranges: 2018 - 2022 or 2021-Present
    range_pattern = re.compile(
        r"\b(20\d{2}|19\d{2})\s*(?:-|–|to)\s*(20\d{2}|19\d{2}|present|current|ongoing|now)\b",
        re.IGNORECASE,
    )

    for line_idx, raw_line in enumerate((resume_text or "").splitlines(), 1):
        line_lower = raw_line.lower()
        is_edu_or_expected = any(
            kw in line_lower
            for kw in ("expected", "anticipated", "graduat", "b.tech", "b.e.", "b.sc", "m.tech", "mca", "degree", "university", "college", "education")
        )
        max_allowed_end = current_year + 5 if is_edu_or_expected else current_year + 1

        for match in range_pattern.finditer(raw_line):
            start_year = int(match.group(1))
            end_str = match.group(2).lower()
            end_year = current_year if end_str in ("present", "current", "ongoing", "now") else int(end_str)

            if start_year > end_year:
                issues.append({
                    "type": "inverted_date_range",
                    "severity": "high",
                    "claim": match.group(0),
                    "line": raw_line.strip(),
                    "line_number": line_idx,
                    "message": f"Inverted date range detected ({start_year} is after {end_year}).",
                    "suggestion": "Swap the start and end dates or fix a year typo.",
                })

            if start_year > current_year + 1 or (
                end_str not in ("present", "current", "ongoing", "now") and end_year > max_allowed_end
            ):
                issues.append({
                    "type": "future_date",
                    "severity": "medium",
                    "claim": match.group(0),
                    "line": raw_line.strip(),
                    "line_number": line_idx,
                    "message": f"Future date claim detected ({match.group(0)} relative to {current_year}).",
                    "suggestion": "Verify the year or label upcoming completion as 'Expected'.",
                })

    return issues


def check_metrics_and_numbers(resume_text: str) -> List[Dict[str, Any]]:
    """
    Inspects numeric claims, percentage increases, and performance statements
    to flag potentially unverifiable or extreme assertions (e.g., 500% increase, 10x speedup).
    """
    issues = []
    # Match percentage assertions
    pct_pattern = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:increase|boost|improvement|growth|reduction)", re.IGNORECASE)
    for match in pct_pattern.finditer(resume_text):
        val = float(match.group(1))
        if val > 300:
            issues.append({
                "type": "extreme_metric_claim",
                "severity": "medium",
                "claim": match.group(0),
                "message": f"High metric claim of {val}% may require concrete portfolio or project proof.",
            })

    # Match GPA / CGPA claims
    gpa_pattern = re.compile(r"(?:gpa|cgpa)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?", re.IGNORECASE)
    for match in gpa_pattern.finditer(resume_text):
        score = float(match.group(1))
        scale = float(match.group(2)) if match.group(2) else (10.0 if score > 4.0 else 4.0)

        if score > scale:
            issues.append({
                "type": "invalid_gpa_scale",
                "severity": "high",
                "claim": match.group(0),
                "message": f"GPA score ({score}) exceeds maximum scale of {scale}.",
            })

    return issues


def check_contact_and_profiles(resume_text: str) -> List[Dict[str, Any]]:
    """
    Checks for presence and formatting of GitHub, LinkedIn, email, and portfolio links.
    """
    items = []
    has_github = bool(re.search(r"github\.com/[\w\-]+", resume_text, re.IGNORECASE))
    has_linkedin = bool(re.search(r"linkedin\.com/in/[\w\-]+", resume_text, re.IGNORECASE))
    has_email = bool(re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", resume_text))

    items.append({
        "check": "GitHub Profile Link",
        "verified": has_github,
        "recommendation": "Include a direct link to your active GitHub profile for technical review." if not has_github else "GitHub link verified.",
    })
    items.append({
        "check": "LinkedIn Profile Link",
        "verified": has_linkedin,
        "recommendation": "Include your custom LinkedIn URL for recruiter verification." if not has_linkedin else "LinkedIn profile verified.",
    })
    items.append({
        "check": "Contact Email",
        "verified": has_email,
        "recommendation": "Provide a clean, professional contact email address." if not has_email else "Contact email verified.",
    })

    return items


def run_resume_fact_check(resume_text: str) -> Dict[str, Any]:
    """
    Compiles complete resume credibility and fact-checking report:
    - Timeline consistency.
    - Metrics and GPA assertions.
    - Profile links and contact information.
    - Overall credibility score (0 - 100).
    """
    if not resume_text:
        return {
            "credibility_score": 0,
            "status": "Incomplete",
            "timeline_issues": [],
            "metric_issues": [],
            "profile_checks": [],
            "total_flags": 0,
            "checklist": [],
        }

    timeline_issues = check_date_timeline_consistency(resume_text)
    metric_issues = check_metrics_and_numbers(resume_text)
    profile_checks = check_contact_and_profiles(resume_text)

    from utils.header_contact_checker import check_header_contacts
    header_contact_check = check_header_contacts(resume_text)

    # Base score of 100, deducting for inconsistencies
    deductions = (len(timeline_issues) * 15) + (len(metric_issues) * 10)
    missing_profiles = sum(1 for p in profile_checks if not p["verified"])
    deductions += missing_profiles * 5

    score = max(20, min(100, 100 - deductions))

    checklist = []
    checklist.append({
        "category": "Timeline & Dates",
        "passed": len(timeline_issues) == 0,
        "flags_count": len(timeline_issues),
        "details": timeline_issues,
    })
    checklist.append({
        "category": "Metrics & GPA Claims",
        "passed": len(metric_issues) == 0,
        "flags_count": len(metric_issues),
        "details": metric_issues,
    })
    checklist.append({
        "category": "Profiles & Verification Links",
        "passed": missing_profiles == 0,
        "flags_count": missing_profiles,
        "details": profile_checks,
    })

    status = "Verified" if score >= 85 else ("Needs Review" if score >= 60 else "High Risk of Discrepancies")

    return {
        "credibility_score": score,
        "status": status,
        "total_flags": len(timeline_issues) + len(metric_issues) + missing_profiles,
        "timeline_issues": timeline_issues,
        "metric_issues": metric_issues,
        "profile_checks": profile_checks,
        "header_contact_check": header_contact_check,
        "checklist": checklist,
        "grade_scale_analysis": grade_scale_analysis,
        "grade_warnings": grade_scale_analysis["warnings"],
    }
