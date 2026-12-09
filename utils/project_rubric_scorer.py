"""
Project Rubric Scorer Service (utils/project_rubric_scorer.py)
==============================================================
Scores each fresher resume project against the tunable rubric in
data/project_rubric_config.json across five dimensions:
1. problem_statement
2. technologies_used
3. own_contribution
4. measurable_result
5. code_or_demo_link

Returns per-project scores, missing criteria, one concrete improvement for each
missing criterion, and a helpful empty-state message when no projects are found.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_RUBRIC_PATH = os.path.join(BASE_DIR, "data", "project_rubric_config.json")

try:
    from utils.readme_generator_service import KNOWN_TECHNOLOGIES
except Exception:
    KNOWN_TECHNOLOGIES = [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "Go", "Rust", "SQL",
        "React", "Next.js", "Node.js", "Express", "Flask", "Django", "FastAPI",
        "PostgreSQL", "MySQL", "MongoDB", "Redis", "Docker", "Kubernetes", "AWS",
        "HTML", "CSS", "Tailwind CSS", "Bootstrap", "TensorFlow", "PyTorch",
    ]

OWNERSHIP_VERBS = {
    "architected", "automated", "built", "configured", "constructed", "created",
    "debugged", "deployed", "designed", "developed", "engineered", "enhanced",
    "established", "implemented", "improved", "integrated", "launched", "led",
    "maintained", "migrated", "optimized", "orchestrated", "owned", "pioneered",
    "programmed", "rebuilt", "redesigned", "reduced", "refactored", "resolved",
    "scaled", "spearheaded", "streamlined", "tested", "trained", "wrote",
}

_PROBLEM_CUE_RE = re.compile(
    r"\b(?:to\s+(?:solve|help|track|manage|automate|reduce|detect|predict|streamline|simplify|enable)|"
    r"for\s+(?:students|users|teams|customers|patients|campus|placement)|"
    r"problem|challenge|solves|addresses|eliminates|prevents)\b",
    re.IGNORECASE,
)

_METRIC_RE = re.compile(
    r"(?:[$₹€£]\s*\d+(?:[.,]\d+)?|\b\d+(?:[.,]\d+)?\s*(?:%|\+|x\b|ms\b|s\b|sec\b|hrs?\b|users?\b|requests?\b|rps\b|qps\b|k\b|m\b))",
    re.IGNORECASE,
)

_LINK_RE = re.compile(
    r"(?:https?://\S+|github\.com/\S+|gitlab\.com/\S+|bitbucket\.org/\S+|\b(?:live\s+demo|demo\s+link|repo(?:sitory)?\s+link)\b)",
    re.IGNORECASE,
)


def load_project_rubric_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load and validate the documented project rubric configuration."""
    target_path = config_path or DEFAULT_RUBRIC_PATH
    with open(target_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    criteria = payload.get("criteria") or []
    if not criteria:
        raise ValueError("Project rubric config must define at least one criterion.")
    return payload


def _extract_technologies(text: str, explicit_techs: Optional[List[str]] = None) -> List[str]:
    found: List[str] = []
    seen = set()
    for t in explicit_techs or []:
        clean = str(t).strip()
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            found.append(clean)
    for tech in KNOWN_TECHNOLOGIES:
        pattern = rf"(?<![a-zA-Z0-9_]){re.escape(tech)}(?![a-zA-Z0-9_])"
        if re.search(pattern, text, re.IGNORECASE) and tech.lower() not in seen:
            seen.add(tech.lower())
            found.append(tech)
    return found


def _evaluate_criterion(key: str, text: str, project: Dict[str, Any]) -> bool:
    if key == "problem_statement":
        if project.get("problem_statement") and str(project["problem_statement"]).strip():
            return True
        if _PROBLEM_CUE_RE.search(text):
            return True
        return False

    if key == "technologies_used":
        techs = _extract_technologies(text, project.get("technologies") or project.get("tech_stack"))
        return len(techs) >= 1

    if key == "own_contribution":
        words = set(re.findall(r"[a-zA-Z]+", text.lower()))
        return bool(words.intersection(OWNERSHIP_VERBS))

    if key == "measurable_result":
        return bool(_METRIC_RE.search(text))

    if key == "code_or_demo_link":
        link_field = str(project.get("link") or project.get("url") or project.get("github_url") or "").strip()
        if link_field:
            return True
        return bool(_LINK_RE.search(text))

    return False


def score_single_project(
    project: Dict[str, Any],
    rubric_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Score a single project dict and return met/missing criteria + concrete improvements."""
    cfg = rubric_config or load_project_rubric_config()
    criteria = cfg.get("criteria") or []

    title = str(project.get("title") or project.get("name") or "Untitled Project").strip()
    description = str(project.get("description") or project.get("summary") or "").strip()
    bullets = project.get("bullets") or []
    if isinstance(bullets, list):
        bullets_text = " ".join(str(b).strip() for b in bullets if b)
    else:
        bullets_text = str(bullets)
    combined_text = " ".join(part for part in (title, description, bullets_text) if part).strip()

    earned_score = 0
    max_score = sum(int(c.get("weight", 0)) for c in criteria)
    met_criteria: List[Dict[str, Any]] = []
    missing_criteria: List[Dict[str, Any]] = []

    for c in criteria:
        key = str(c["key"])
        weight = int(c.get("weight", 0))
        passed = _evaluate_criterion(key, combined_text, project)
        entry = {
            "key": key,
            "label": str(c.get("label") or key),
            "weight": weight,
            "description": str(c.get("description") or ""),
            "passed": passed,
        }
        if passed:
            earned_score += weight
            met_criteria.append(entry)
        else:
            entry["concrete_improvement"] = str(c.get("concrete_improvement") or "")
            missing_criteria.append(entry)

    return {
        "title": title,
        "description": description or bullets_text,
        "score": earned_score,
        "max_score": max_score,
        "met_criteria": met_criteria,
        "missing_criteria": missing_criteria,
        "detected_technologies": _extract_technologies(
            combined_text, project.get("technologies") or project.get("tech_stack")
        ),
    }


def score_resume_projects(
    projects: Optional[List[Dict[str, Any]]],
    rubric_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Score all projects on a resume or return a helpful message when none exist."""
    cfg = rubric_config or load_project_rubric_config()
    clean_projects = [p for p in (projects or []) if isinstance(p, dict) and (p.get("title") or p.get("name") or p.get("description"))]

    if not clean_projects:
        return {
            "has_projects": False,
            "project_count": 0,
            "average_score": 0,
            "max_score": sum(int(c.get("weight", 0)) for c in (cfg.get("criteria") or [])),
            "projects": [],
            "empty_message": cfg.get(
                "empty_projects_message",
                "No projects were detected in your resume. Add 1-2 projects with problem, tech stack, your contribution, metrics, and a code/demo link.",
            ),
            "rubric_documentation": cfg.get("documentation", {}),
        }

    scored = [score_single_project(p, rubric_config=cfg) for p in clean_projects]
    avg_score = int(round(sum(p["score"] for p in scored) / len(scored)))
    return {
        "has_projects": True,
        "project_count": len(scored),
        "average_score": avg_score,
        "max_score": scored[0]["max_score"],
        "projects": scored,
        "empty_message": "",
        "rubric_documentation": cfg.get("documentation", {}),
    }


def evaluate_projects_from_analysis(
    analysis_record: Dict[str, Any],
    resume_text: str = "",
    config_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract projects from an analysis record / resume text and score them."""
    cfg = load_project_rubric_config(config_path=config_path)
    results = (analysis_record or {}).get("results") or {}
    resume_analysis = results.get("resume_analysis") or {}
    raw_projects = resume_analysis.get("projects") or []

    if not raw_projects and resume_text and re.search(r"\bprojects?\b", resume_text, re.IGNORECASE):
        try:
            from utils.readme_generator_service import extract_resume_projects
            raw_projects = extract_resume_projects(resume_text) or []
        except Exception:
            raw_projects = []

    return score_resume_projects(raw_projects, rubric_config=cfg)
