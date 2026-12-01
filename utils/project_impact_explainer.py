"""
Project Impact-Score Explanations Subsystem (utils/project_impact_explainer.py)
==============================================================================
Calculates and decomposes project impact ratings into transparent, individual
dimensions: measurable outcomes, code quality, collaboration & version control,
documentation, automated testing, and real-world usefulness (Issue #820).
"""

from typing import Dict, Any, List, Optional

DIMENSION_WEIGHTS = {
    "measurable_outcomes": {
        "weight": 25,
        "name": "Measurable Outcomes & Metrics",
        "description": "Quantified impact (e.g. latency reduced, users served, accuracy gained).",
    },
    "code_quality": {
        "weight": 20,
        "name": "Code Architecture & Patterns",
        "description": "Modular design, adherence to style guides, separation of concerns.",
    },
    "testing_and_ci": {
        "weight": 15,
        "name": "Testing & Automated CI",
        "description": "Unit/integration test coverage, automated build workflows.",
    },
    "documentation": {
        "weight": 15,
        "name": "Documentation & Setup Guide",
        "description": "Comprehensive README, API contracts, deployment steps.",
    },
    "real_world_usefulness": {
        "weight": 15,
        "name": "Practical Utility & Live Deployment",
        "description": "Solves a real problem; live demo, hosted URL or working package.",
    },
    "collaboration": {
        "weight": 10,
        "name": "Collaboration & Version Control",
        "description": "Meaningful git history, PRs, issue tracking, peer reviews.",
    },
}


def evaluate_project_impact_score(
    project_title: str,
    evidence: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Evaluates project quality/impact and produces a full breakdown of dimension scores and explanations.
    evidence keys: has_metrics (bool), has_tests (bool), has_docs (bool), is_deployed (bool),
                   has_clean_git (bool), has_modular_code (bool).
    """
    ev = evidence or {}
    breakdown: List[Dict[str, Any]] = []
    total_score = 0

    # 1. Measurable Outcomes
    has_metrics = ev.get("has_metrics", False)
    m_score = 25 if has_metrics else 8
    total_score += m_score
    breakdown.append({
        "dimension": "measurable_outcomes",
        "name": DIMENSION_WEIGHTS["measurable_outcomes"]["name"],
        "score": m_score,
        "max_score": 25,
        "status": "Strong" if has_metrics else "Needs Improvement",
        "explanation": "Includes quantitative benchmarks and outcome statistics." if has_metrics else "Add specific percentage improvements, latency numbers, or user counts to boost impact.",
    })

    # 2. Code Quality
    has_clean_code = ev.get("has_modular_code", True)
    cq_score = 20 if has_clean_code else 10
    total_score += cq_score
    breakdown.append({
        "dimension": "code_quality",
        "name": DIMENSION_WEIGHTS["code_quality"]["name"],
        "score": cq_score,
        "max_score": 20,
        "status": "Strong" if has_clean_code else "Fair",
        "explanation": "Clear modular design with organized files and descriptive variable naming." if has_clean_code else "Refactor monolith scripts into cohesive modules.",
    })

    # 3. Testing & CI
    has_tests = ev.get("has_tests", False)
    t_score = 15 if has_tests else 3
    total_score += t_score
    breakdown.append({
        "dimension": "testing_and_ci",
        "name": DIMENSION_WEIGHTS["testing_and_ci"]["name"],
        "score": t_score,
        "max_score": 15,
        "status": "Strong" if has_tests else "Critical Gap",
        "explanation": "Comprehensive unit or integration tests verified in CI pipeline." if has_tests else "Adding pytest or integration tests significantly enhances recruiter confidence.",
    })

    # 4. Documentation
    has_docs = ev.get("has_docs", True)
    d_score = 15 if has_docs else 5
    total_score += d_score
    breakdown.append({
        "dimension": "documentation",
        "name": DIMENSION_WEIGHTS["documentation"]["name"],
        "score": d_score,
        "max_score": 15,
        "status": "Strong" if has_docs else "Needs Improvement",
        "explanation": "Detailed README with architecture diagrams and reproduction steps." if has_docs else "Provide quickstart and prerequisites instructions.",
    })

    # 5. Real-World Usefulness & Deployment
    is_deployed = ev.get("is_deployed", False)
    u_score = 15 if is_deployed else 7
    total_score += u_score
    breakdown.append({
        "dimension": "real_world_usefulness",
        "name": DIMENSION_WEIGHTS["real_world_usefulness"]["name"],
        "score": u_score,
        "max_score": 15,
        "status": "Strong" if is_deployed else "Fair",
        "explanation": "Live demo / deployment URL verified and functional." if is_deployed else "Deploy on Vercel, Render, or Docker for instant live recruiter evaluation.",
    })

    # 6. Collaboration
    has_git = ev.get("has_clean_git", True)
    c_score = 10 if has_git else 4
    total_score += c_score
    breakdown.append({
        "dimension": "collaboration",
        "name": DIMENSION_WEIGHTS["collaboration"]["name"],
        "score": c_score,
        "max_score": 10,
        "status": "Strong" if has_git else "Fair",
        "explanation": "Regular commits with descriptive messages and branch hygiene." if has_git else "Maintain atomic commits and descriptive PR descriptions.",
    })

    # Overall label
    tier = "Exceptional" if total_score >= 85 else ("Solid" if total_score >= 65 else "Developing")

    return {
        "success": True,
        "project_title": project_title,
        "total_impact_score": total_score,
        "max_possible_score": 100,
        "quality_tier": tier,
        "dimension_breakdown": breakdown,
        "top_improvement_recommendation": next(
            (b["explanation"] for b in breakdown if b["status"] in ("Critical Gap", "Needs Improvement")),
            "Project shows excellent overall engineering standards.",
        ),
    }
