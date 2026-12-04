"""
Skill Category Radar & Coverage Service
=======================================
Groups resume and target-role skills into standardized categories
(Languages, Frameworks & Libraries, Databases, Tools & Testing,
Cloud & DevOps, Soft Skills) and computes per-category coverage for
radar chart visualization, accessible table fallback, and screen-reader summary.

Handles categories with zero skills safely without division-by-zero errors.
"""

from typing import Any, Dict, Iterable, List, Optional, Tuple

SKILL_CATEGORIES: List[Tuple[str, str]] = [
    ("languages", "Languages"),
    ("frameworks", "Frameworks & Libraries"),
    ("databases", "Databases"),
    ("tools", "Tools & Testing"),
    ("cloud", "Cloud & DevOps"),
    ("soft_skills", "Soft Skills"),
]

CATEGORY_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "languages": (
        "python", "java", "c++", "c#", "c", "javascript", "typescript", "go", "golang",
        "rust", "kotlin", "swift", "dart", "ruby", "php", "scala", "r", "matlab",
        "html", "css", "sass", "bash", "shell", "sql", "pl/sql", "t-sql",
    ),
    "frameworks": (
        "react", "react native", "angular", "vue", "vue.js", "next.js", "nuxt",
        "node.js", "express", "express.js", "django", "flask", "fastapi",
        "spring", "spring boot", "hibernate", "asp.net", "flutter", "jquery",
        "tailwind", "tailwind css", "bootstrap", "redux", "graphql",
        "pytorch", "tensorflow", "keras", "scikit-learn", "pandas", "numpy", "opencv",
    ),
    "databases": (
        "postgresql", "postgres", "mysql", "sqlite", "mongodb", "redis",
        "cassandra", "oracle", "dynamodb", "firebase", "firestore",
        "elasticsearch", "mariadb", "sql server", "nosql", "dbms",
    ),
    "tools": (
        "git", "github", "gitlab", "bitbucket", "docker", "postman", "pytest",
        "jest", "junit", "selenium", "cypress", "playwright", "unit testing",
        "linux", "unix", "vs code", "webpack", "vite", "maven", "gradle",
        "jira", "figma", "tableau", "power bi", "excel", "rest apis", "restful apis",
        "kafka", "rabbitmq", "websockets", "oop", "data structures", "algorithms",
    ),
    "cloud": (
        "aws", "amazon web services", "azure", "microsoft azure", "gcp",
        "google cloud", "kubernetes", "k8s", "terraform", "ansible",
        "ci/cd", "github actions", "jenkins", "nginx", "serverless",
        "cloud computing", "microservices", "ecs", "eks", "lambda",
    ),
    "soft_skills": (
        "communication", "leadership", "teamwork", "collaboration",
        "problem solving", "critical thinking", "time management",
        "agile", "scrum", "mentoring", "presentation", "adaptability",
        "project management", "stakeholder management", "public speaking",
    ),
}


def categorize_skill(skill_name: str) -> str:
    """
    Maps a skill string into one of the 6 canonical category IDs.
    Falls back to 'tools' for unrecognized technical skills.
    """
    if not skill_name or not isinstance(skill_name, str):
        return "tools"

    norm = skill_name.strip().lower()
    if not norm:
        return "tools"

    # Exact match first
    for cat_id, keywords in CATEGORY_KEYWORDS.items():
        if norm in keywords:
            return cat_id

    # Substring match (check longer keywords first, skip single-char 'c' / 'r')
    for cat_id, keywords in CATEGORY_KEYWORDS.items():
        for kw in sorted(keywords, key=len, reverse=True):
            if len(kw) <= 2:
                continue
            if kw in norm:
                return cat_id

    return "tools"


def _dedupe_skills(skills: Optional[Iterable[Any]]) -> List[str]:
    seen = set()
    cleaned: List[str] = []
    if not skills:
        return cleaned
    for item in skills:
        if isinstance(item, dict):
            val = str(item.get("missing_skill") or item.get("skill") or item.get("name") or "").strip()
        else:
            val = str(item).strip()
        if not val:
            continue
        key = val.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(val)
    return cleaned


def build_skill_radar_data(
    matched_skills: Optional[Iterable[Any]] = None,
    missing_skills: Optional[Iterable[Any]] = None,
    extra_resume_skills: Optional[Iterable[Any]] = None,
) -> Dict[str, Any]:
    """
    Builds synchronized data for both the Radar Chart and the accessible Table Fallback.

    - `resume_coverage_pct`: percentage of target-role skills in that category covered by
      the resume (or 100 if the resume has skills in a category with no role requirements,
      and 0 when a category has no skills at all).
    - `role_target_pct`: 100 if the target role requires skills in that category, else 0.
    """
    matched_list = _dedupe_skills(matched_skills)
    matched_keys = {s.lower() for s in matched_list}

    missing_list = [
        s for s in _dedupe_skills(missing_skills)
        if s.lower() not in matched_keys
    ]
    missing_keys = {s.lower() for s in missing_list}

    extra_list = [
        s for s in _dedupe_skills(extra_resume_skills)
        if s.lower() not in matched_keys and s.lower() not in missing_keys
    ]

    buckets: Dict[str, Dict[str, List[str]]] = {
        cat_id: {"matched": [], "missing": [], "extra": []}
        for cat_id, _ in SKILL_CATEGORIES
    }

    for skill in matched_list:
        buckets[categorize_skill(skill)]["matched"].append(skill)
    for skill in missing_list:
        buckets[categorize_skill(skill)]["missing"].append(skill)
    for skill in extra_list:
        buckets[categorize_skill(skill)]["extra"].append(skill)

    categories: List[Dict[str, Any]] = []
    labels: List[str] = []
    resume_series: List[int] = []
    target_role_series: List[int] = []

    for cat_id, cat_label in SKILL_CATEGORIES:
        b = buckets[cat_id]
        matched = b["matched"]
        missing = b["missing"]
        extra = b["extra"]

        resume_skills = matched + extra
        role_skills = matched + missing

        if len(role_skills) > 0:
            resume_pct = int(round((len(matched) / len(role_skills)) * 100))
            role_pct = 100
        elif len(resume_skills) > 0:
            resume_pct = 100
            role_pct = 0
        else:
            resume_pct = 0
            role_pct = 0

        categories.append({
            "id": cat_id,
            "label": cat_label,
            "matched": matched,
            "missing": missing,
            "extra_resume": extra,
            "resume_count": len(resume_skills),
            "role_count": len(role_skills),
            "resume_coverage_pct": resume_pct,
            "role_target_pct": role_pct,
            "has_skills": (len(resume_skills) + len(missing)) > 0,
        })
        labels.append(cat_label)
        resume_series.append(resume_pct)
        target_role_series.append(role_pct)

    populated = [c for c in categories if c["has_skills"]]
    if populated:
        strongest = max(populated, key=lambda c: c["resume_coverage_pct"])
        weakest = min(populated, key=lambda c: c["resume_coverage_pct"])
        accessible_summary = (
            f"Skill coverage across {len(populated)} active categories: "
            f"strongest in {strongest['label']} ({strongest['resume_coverage_pct']}% coverage), "
            f"lowest in {weakest['label']} ({weakest['resume_coverage_pct']}% coverage). "
            f"Total matched skills: {len(matched_list)}; total missing skills: {len(missing_list)}."
        )
    else:
        accessible_summary = "No categorized skills were found for this evaluation yet."

    return {
        "labels": labels,
        "resume_series": resume_series,
        "target_role_series": target_role_series,
        "categories": categories,
        "total_matched": len(matched_list),
        "total_missing": len(missing_list),
        "accessible_summary": accessible_summary,
    }


def build_skill_radar_from_analysis(
    analysis_record: Optional[Dict[str, Any]],
    role_gap_analysis: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extracts matched, missing, and extra resume skills from an analysis record."""
    if not isinstance(analysis_record, dict):
        return build_skill_radar_data([], [], [])

    results = analysis_record.get("results") or {}
    if not isinstance(results, dict):
        results = {}

    job_match = results.get("job_match") or {}
    resume_analysis = results.get("resume_analysis") or {}
    skill_gap = results.get("skill_gap") or []

    matched = job_match.get("matched_skills") or []
    missing = list(job_match.get("missing_skills") or [])
    if not missing and isinstance(skill_gap, list):
        missing = skill_gap
    if not missing and isinstance(resume_analysis.get("missing_skills"), list):
        missing = resume_analysis.get("missing_skills")

    extra_resume = resume_analysis.get("skills") or resume_analysis.get("strengths_skills") or []

    if isinstance(role_gap_analysis, dict) and not matched and not missing:
        matched = role_gap_analysis.get("matched_skills") or []
        missing = role_gap_analysis.get("missing_skills") or []

    return build_skill_radar_data(
        matched_skills=matched,
        missing_skills=missing,
        extra_resume_skills=extra_resume,
    )
