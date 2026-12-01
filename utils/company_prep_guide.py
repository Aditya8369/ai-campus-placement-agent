"""
Company-Specific Preparation Guide (utils/company_prep_guide.py)
================================================================
Provides structured preparation resources for top campus recruiting companies.
Covers interview process, key focus areas, online assessments, and curated tips
so students can target their preparation effectively (Issue #804).
"""

from typing import Dict, Any, List

# ---------------------------------------------------------------------------
# Company knowledge base
# ---------------------------------------------------------------------------

COMPANY_GUIDES: Dict[str, Dict[str, Any]] = {
    "google": {
        "display_name": "Google",
        "industry": "Technology",
        "process_stages": [
            "Online Coding Test (90 min, 2–3 problems)",
            "Phone/Video Screen (45 min, 1 coding problem)",
            "Onsite / Virtual Interviews (4–5 rounds: coding + system design + behavioural)",
        ],
        "focus_areas": [
            "Data structures & algorithms (arrays, trees, graphs, DP)",
            "System design (scalability, distributed systems)",
            "Problem-solving speed and code quality",
            "Behavioural questions around leadership and teamwork",
        ],
        "recommended_resources": [
            "LeetCode — Medium/Hard problems",
            "Designing Data-Intensive Applications (book)",
            "Google SWE interview prep guide (careers.google.com)",
        ],
        "key_tips": [
            "Practice coding out loud — Googlers value clear communication.",
            "Think about edge cases before writing any code.",
            "Brush up on Big-O analysis; every solution needs complexity discussion.",
        ],
        "avg_difficulty": "High",
        "package_range_lpa": "30–50+ LPA",
    },
    "microsoft": {
        "display_name": "Microsoft",
        "industry": "Technology",
        "process_stages": [
            "Coding Assessment (online, 3 problems in 90 min)",
            "Technical Interviews (2–3 rounds: DSA + system design)",
            "Hiring Manager / HR round",
        ],
        "focus_areas": [
            "Object-oriented design",
            "Trees, graphs, dynamic programming",
            "Azure cloud concepts for cloud roles",
            "Behavioural fit (Growth Mindset culture)",
        ],
        "recommended_resources": [
            "LeetCode Microsoft tagged problems",
            "Cracking the Coding Interview",
            "Microsoft Learn (learn.microsoft.com)",
        ],
        "key_tips": [
            "Explain your thought process before writing code.",
            "Microsoft values curiosity — ask clarifying questions.",
            "Prepare real examples of challenges you've overcome.",
        ],
        "avg_difficulty": "High",
        "package_range_lpa": "25–45 LPA",
    },
    "amazon": {
        "display_name": "Amazon",
        "industry": "Technology / E-commerce",
        "process_stages": [
            "Online Assessment (2 coding problems + work-simulation test)",
            "Phone Screen or Video Interview (DSA + LP questions)",
            "Virtual Onsite — 'Loop' (4–6 rounds, every round has LP questions)",
        ],
        "focus_areas": [
            "14 Leadership Principles (every round uses STAR stories)",
            "Data structures, graphs, and string problems",
            "System design for large-scale distributed systems",
        ],
        "recommended_resources": [
            "Amazon Leadership Principles guide",
            "LeetCode Amazon tagged problems",
            "\"Working Backwards\" by Bryar & Carr (LP culture insight)",
        ],
        "key_tips": [
            "Prepare 2–3 STAR stories for every Leadership Principle.",
            "Expect LP questions in every technical round — not just HR.",
            "Amazon favours candidates who own their mistakes and show ownership.",
        ],
        "avg_difficulty": "High",
        "package_range_lpa": "30–50 LPA",
    },
    "infosys": {
        "display_name": "Infosys",
        "industry": "IT Services",
        "process_stages": [
            "InfyTQ / Online Aptitude Test (Quant, Verbal, Reasoning, Coding)",
            "Hackathon / Technical Test (optional, for specialist track)",
            "Technical Interview (basics of CS fundamentals + projects)",
            "HR Interview",
        ],
        "focus_areas": [
            "Quantitative aptitude and logical reasoning",
            "Basic data structures and C/Java/Python fundamentals",
            "DBMS, OS, and Computer Networks",
            "Communication skills",
        ],
        "recommended_resources": [
            "RS Aggarwal Quantitative Aptitude",
            "GeeksforGeeks Infosys preparation",
            "InfyTQ platform practice tests",
        ],
        "key_tips": [
            "Practice time management — aptitude sections are speed-based.",
            "Be thorough on OOPS concepts and SQL queries.",
            "HR round focuses on adaptability and willingness to relocate.",
        ],
        "avg_difficulty": "Medium",
        "package_range_lpa": "3.6–9 LPA",
    },
    "tcs": {
        "display_name": "TCS",
        "industry": "IT Services",
        "process_stages": [
            "TCS NQT (National Qualifier Test) — Cognitive + Technical + Coding",
            "Technical Interview",
            "Managerial Round (selected candidates)",
            "HR Interview",
        ],
        "focus_areas": [
            "NQT Cognitive Skills (Verbal, Reasoning, Numerical)",
            "Coding in C/C++/Java/Python (1–2 problems)",
            "Programming fundamentals and project discussions",
        ],
        "recommended_resources": [
            "TCS NQT preparation portal (tcsion.com)",
            "PrepInsta TCS mock tests",
            "GeeksforGeeks TCS previous questions",
        ],
        "key_tips": [
            "Register early and attempt TCS NQT mock tests.",
            "Answers in NQT Verbal section have tricky grammar rules — practice.",
            "Discuss academic projects confidently during the technical interview.",
        ],
        "avg_difficulty": "Low-Medium",
        "package_range_lpa": "3.3–7 LPA",
    },
    "wipro": {
        "display_name": "Wipro",
        "industry": "IT Services",
        "process_stages": [
            "Online Test (AMCAT-based: Aptitude + Coding + English)",
            "Technical Interview",
            "HR Interview",
        ],
        "focus_areas": [
            "Aptitude: Quant, Logical, Verbal",
            "Programming basics and debugging",
            "Resume-based project questions",
        ],
        "recommended_resources": [
            "AMCAT sample papers",
            "PrepInsta Wipro preparation",
            "W3Schools for quick programming refreshers",
        ],
        "key_tips": [
            "AMCAT adapts difficulty based on your answers — don't skip.",
            "Have a crisp 2-minute self-introduction ready.",
            "Wipro values attitude and willingness to learn over depth.",
        ],
        "avg_difficulty": "Low-Medium",
        "package_range_lpa": "3.5–6.5 LPA",
    },
    "deloitte": {
        "display_name": "Deloitte",
        "industry": "Consulting / Professional Services",
        "process_stages": [
            "Online Aptitude Test (Quant, Verbal, Reasoning)",
            "Group Discussion (GD)",
            "Technical Interview (IT/Analyst roles)",
            "HR Interview",
        ],
        "focus_areas": [
            "Analytical reasoning and case-solving mindset",
            "Communication and GD presence",
            "ERP and analytics knowledge for tech roles",
            "Current affairs awareness",
        ],
        "recommended_resources": [
            "Deloitte Careers sample questions",
            "Case in Point (book) for consulting mindset",
            "The Hindu for current affairs GD topics",
        ],
        "key_tips": [
            "GD is judged on content AND communication — balance both.",
            "Show structured thinking in every answer.",
            "Deloitte values diversity of thought — bring unique perspectives.",
        ],
        "avg_difficulty": "Medium",
        "package_range_lpa": "6–12 LPA",
    },
    "default": {
        "display_name": "Generic Company",
        "industry": "Technology",
        "process_stages": [
            "Online Assessment (Aptitude + Coding)",
            "Technical Interview",
            "HR Interview",
        ],
        "focus_areas": [
            "Data structures and algorithms",
            "CS fundamentals (OS, DBMS, Networks, OOPs)",
            "Resume-based project discussion",
            "Communication and behavioural questions",
        ],
        "recommended_resources": [
            "LeetCode Easy/Medium problems",
            "GeeksforGeeks company-wise preparation",
            "InterviewBit structured tracks",
        ],
        "key_tips": [
            "Research the company's products and culture before the interview.",
            "Prepare STAR-format answers for behavioural questions.",
            "Practice speaking your solution aloud as you code.",
        ],
        "avg_difficulty": "Medium",
        "package_range_lpa": "Varies",
    },
}


def get_company_prep_guide(company_name: str) -> Dict[str, Any]:
    """
    Returns the preparation guide for the requested company.
    Falls back to a generic guide if the company is not in the knowledge base.

    Args:
        company_name: Company name as typed by the user (case-insensitive).

    Returns:
        Dict with process_stages, focus_areas, resources, tips, and metadata.
    """
    key = company_name.strip().lower()
    # Fuzzy match: check if key is a substring of a known company
    matched_key = "default"
    for k in COMPANY_GUIDES:
        if k == "default":
            continue
        if k in key or key in k:
            matched_key = k
            break

    guide = COMPANY_GUIDES[matched_key].copy()
    guide["query"] = company_name
    guide["matched_company"] = matched_key != "default"
    guide["total_stages"] = len(guide["process_stages"])
    guide["total_focus_areas"] = len(guide["focus_areas"])
    return {"success": True, "guide": guide}


def list_supported_companies() -> Dict[str, Any]:
    """Returns the list of companies with dedicated guides."""
    companies = [
        {"key": k, "display_name": v["display_name"], "industry": v["industry"]}
        for k, v in COMPANY_GUIDES.items()
        if k != "default"
    ]
    return {"success": True, "companies": companies, "total": len(companies)}
