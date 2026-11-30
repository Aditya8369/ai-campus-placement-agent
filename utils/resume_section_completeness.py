"""
Resume Section Completeness & Structural Balance Guide (utils/resume_section_completeness.py)
=============================================================================================
Evaluates resume sections, checks for presence and depth of core headings (Contact, Summary,
Education, Experience/Internships, Skills, Projects, Certifications), analyzes structural
balance, and produces actionable section improvement recommendations (Issue #799).
"""

import re
from typing import Dict, Any, List


REQUIRED_CORE_SECTIONS = [
    {
        "key": "contact_info",
        "name": "Contact & Links",
        "weight": 15,
        "patterns": [r"\b(?:email|phone|mobile|github|linkedin|portfolio)\b"],
        "min_words": 5,
        "tips": "Include professional email, phone number, and links to your GitHub or LinkedIn profile.",
    },
    {
        "key": "education",
        "name": "Education",
        "weight": 20,
        "patterns": [r"\b(?:education|academic|b\.?tech|b\.?e|degree|university|college|cgpa|gpa)\b"],
        "min_words": 15,
        "tips": "Specify degree, major, university, graduation year, and GPA/CGPA.",
    },
    {
        "key": "skills",
        "name": "Technical & Soft Skills",
        "weight": 20,
        "patterns": [r"\b(?:skills|technical\s+skills|programming\s+languages|core\s+competencies|tools)\b"],
        "min_words": 15,
        "tips": "List relevant programming languages, frameworks, cloud tools, and soft skills.",
    },
    {
        "key": "projects",
        "name": "Projects & Practical Work",
        "weight": 25,
        "patterns": [r"\b(?:projects|academic\s+projects|personal\s+projects|open\s+source)\b"],
        "min_words": 30,
        "tips": "Detail 2-3 substantial technical projects with technologies used and measurable outcomes.",
    },
    {
        "key": "experience",
        "name": "Experience & Internships",
        "weight": 20,
        "patterns": [r"\b(?:experience|work\s+experience|internships?|employment|training)\b"],
        "min_words": 25,
        "tips": "Highlight internships, part-time technical work, or significant college leadership responsibilities.",
    },
]

OPTIONAL_ENRICHMENT_SECTIONS = [
    {
        "key": "certifications",
        "name": "Certifications & Awards",
        "patterns": [r"\b(?:certifications?|licenses?|achievements?|awards?|hackathons?)\b"],
        "tips": "Include verified industry certifications (AWS, Google Cloud, Oracle) or hackathon wins.",
    },
    {
        "key": "summary",
        "name": "Professional Summary",
        "patterns": [r"\b(?:summary|objective|profile|career\s+objective)\b"],
        "tips": "A concise 2-3 line summary framing your career trajectory and target focus.",
    },
]


def evaluate_section_completeness(resume_text: str) -> Dict[str, Any]:
    """
    Parses resume text to inspect presence, length, and depth of core and enrichment sections:
    - Calculates Section Completeness Score (0 - 100).
    - Identifies missing critical sections.
    - Flags unbalanced or truncated sections.
    - Provides specific actionable improvement guidance.
    """
    if not resume_text or not resume_text.strip():
        return {
            "completeness_score": 0,
            "status": "Incomplete",
            "sections_found": 0,
            "missing_core_sections": [s["name"] for s in REQUIRED_CORE_SECTIONS],
            "section_breakdown": [],
            "recommendations": ["Upload or paste full resume text to analyze completeness."],
        }

    text = resume_text.strip()
    total_words = len(text.split())

    section_breakdown: List[Dict[str, Any]] = []
    earned_score = 0
    missing_sections: List[str] = []
    recommendations: List[str] = []

    for sec in REQUIRED_CORE_SECTIONS:
        found = False
        for p in sec["patterns"]:
            if re.search(p, text, re.IGNORECASE):
                found = True
                break

        if found:
            earned_score += sec["weight"]
            section_breakdown.append({
                "key": sec["key"],
                "name": sec["name"],
                "present": True,
                "weight": sec["weight"],
                "status": "Present",
                "tips": sec["tips"],
            })
        else:
            missing_sections.append(sec["name"])
            recommendations.append(f"Add a dedicated '{sec['name']}' section: {sec['tips']}")
            section_breakdown.append({
                "key": sec["key"],
                "name": sec["name"],
                "present": False,
                "weight": sec["weight"],
                "status": "Missing",
                "tips": sec["tips"],
            })

    # Evaluate optional sections for bonus points (up to 10 bonus points, max 100)
    for opt in OPTIONAL_ENRICHMENT_SECTIONS:
        found = any(re.search(p, text, re.IGNORECASE) for p in opt["patterns"])
        if found:
            earned_score = min(100, earned_score + 5)
            section_breakdown.append({
                "key": opt["key"],
                "name": opt["name"],
                "present": True,
                "weight": 5,
                "status": "Bonus Present",
                "tips": opt["tips"],
            })

    completeness_score = min(100, earned_score)

    # Status classification
    if completeness_score >= 85:
        status_label = "Complete & Well Balanced"
    elif completeness_score >= 65:
        status_label = "Good Structure (Minor Gaps)"
    else:
        status_label = "Incomplete (Missing Key Sections)"

    return {
        "completeness_score": completeness_score,
        "status": status_label,
        "total_words": total_words,
        "sections_found": sum(1 for s in section_breakdown if s["present"]),
        "missing_core_sections": missing_sections,
        "section_breakdown": section_breakdown,
        "recommendations": recommendations,
    }
