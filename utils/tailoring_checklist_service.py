"""
Job-Specific Resume Tailoring Checklist Service (#1225)
======================================================
Deterministically compares extracted resume sections against job description
requirements to produce a short, prioritized checklist of concrete edits:
1. Missing JD keywords to add and the exact resume section where each belongs.
2. Matching projects to move up (within Projects or relative to other sections).
3. Overlong or low-relevance sections to shorten for focus.
4. Bullet quantification suggestions when outcomes lack measurable numbers.

Persists ticked checklist items per analysis ID, supports optional AI wording
assistance without blocking the deterministic workflow, and computes job-match
deltas on re-run.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from utils.ats_score_service import COMMON_TECH_SKILLS
from utils.resume_keyword_highlighter import (
    EXPERIENCE_KEYWORDS,
    PROJECTS_KEYWORDS,
    get_analysis_resume_text,
    suggest_section_for_keyword,
)

logger = logging.getLogger(__name__)

MAX_CHECKLIST_ITEMS = 8
MAX_KEYWORD_ITEMS = 4
TOTAL_WORD_SOFT_LIMIT = 750

SECTION_WORD_LIMITS: Dict[str, Tuple[int, int, str]] = {
    "summary": (75, 45, "Professional Summary"),
    "education": (100, 60, "Education"),
    "skills": (120, 75, "Technical Skills"),
    "achievements": (100, 60, "Achievements & Certifications"),
    "projects": (300, 200, "Projects"),
    "experience": (320, 220, "Work Experience"),
}

SECTION_LABELS: Dict[str, str] = {
    "summary": "Summary",
    "education": "Education",
    "skills": "Technical Skills",
    "projects": "Projects",
    "experience": "Work Experience",
    "achievements": "Achievements",
}

_SECTION_HEADING_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "summary",
        re.compile(
            r"^(?:professional\s+summary|executive\s+summary|career\s+objective|summary|objective|profile|about\s+me)$",
            re.IGNORECASE,
        ),
    ),
    (
        "education",
        re.compile(
            r"^(?:education|academic\s+background|academics|qualifications|academic\s+qualifications)$",
            re.IGNORECASE,
        ),
    ),
    (
        "skills",
        re.compile(
            r"^(?:technical\s+skills|skills\s*&\s*tools|core\s+competencies|skills|technologies|tech\s+stack|key\s+skills|programming\s+languages)$",
            re.IGNORECASE,
        ),
    ),
    (
        "projects",
        re.compile(
            r"^(?:academic\s+projects|key\s+projects|personal\s+projects|portfolio\s+projects|technical\s+projects|projects)$",
            re.IGNORECASE,
        ),
    ),
    (
        "experience",
        re.compile(
            r"^(?:work\s+experience|professional\s+experience|experience|employment\s+history|work\s+history|internships|internship\s+experience)$",
            re.IGNORECASE,
        ),
    ),
    (
        "achievements",
        re.compile(
            r"^(?:achievements|awards|honors|honors\s*&\s*awards|awards\s*&\s*achievements|accomplishments|certifications\s*&\s*achievements|certifications|extracurricular\s+activities)$",
            re.IGNORECASE,
        ),
    ),
)

_DECORATOR_PREFIX_RE = re.compile(r"^(?:[\s#*_~=>\-•·●|]+|\d+[.)]\s+)+")
_DECORATOR_SUFFIX_RE = re.compile(r"[\s:\-=•·|]+$")
_METRIC_RE = re.compile(
    r"(?<!\w)\d+(?:\.\d+)?\s*(?:%|\+|(?:percent|x|ms|s|sec|kb|mb|gb|k|m|users|requests|rps|qps)\b)",
    re.IGNORECASE,
)

EXTRA_TECH_TERMS: Tuple[str, ...] = (
    "fastapi", "flask", "django", "spring boot", "node.js", "react", "angular",
    "vue", "typescript", "javascript", "python", "java", "golang", "c++",
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "sqlite",
    "docker", "kubernetes", "aws", "gcp", "azure", "terraform", "kafka",
    "rabbitmq", "graphql", "rest api", "restful api", "microservices", "ci/cd",
    "git", "linux", "pytest", "unit testing", "pytorch", "tensorflow",
    "scikit-learn", "pandas", "sql", "oauth", "jwt", "agile", "scrum",
)


def _stable_item_id(category: str, target: str, key: str) -> str:
    raw = f"{category}:{target}:{key}".lower()
    return f"tailor_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:12]}"


def ensure_tailoring_checklist_table(conn: sqlite3.Connection) -> None:
    """Ensures `resume_tailoring_checklist_state` table and index exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS resume_tailoring_checklist_state (
            id TEXT PRIMARY KEY,
            analysis_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            student_id TEXT NOT NULL DEFAULT 'default_student',
            is_completed INTEGER NOT NULL DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(analysis_id, item_id)
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_tailoring_chk_analysis "
        "ON resume_tailoring_checklist_state(analysis_id)"
    )
    conn.commit()


def get_completed_checklist_items(
    analysis_id: str,
    conn: Optional[sqlite3.Connection] = None,
) -> Set[str]:
    """Returns completed checklist `item_id` values persisted for `analysis_id`."""
    aid = str(analysis_id or "").strip()
    if not aid:
        return set()

    close_after = False
    if conn is None:
        from utils.database import get_db_connection
        conn = get_db_connection()
        close_after = True

    try:
        ensure_tailoring_checklist_table(conn)
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT item_id FROM resume_tailoring_checklist_state
            WHERE analysis_id = ? AND is_completed = 1
            """,
            (aid,),
        )
        return {str(row[0]) for row in cursor.fetchall() if row[0]}
    finally:
        if close_after:
            conn.close()


def set_checklist_item_status(
    analysis_id: str,
    item_id: str,
    completed: bool,
    student_id: str = "default_student",
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Persists ticked/unticked status for a single checklist item under `analysis_id`."""
    aid = str(analysis_id or "").strip()
    iid = str(item_id or "").strip()
    if not aid:
        raise ValueError("analysis_id is required.")
    if not iid:
        raise ValueError("item_id is required.")

    close_after = False
    if conn is None:
        from utils.database import get_db_connection
        conn = get_db_connection()
        close_after = True

    try:
        ensure_tailoring_checklist_table(conn)
        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            INSERT INTO resume_tailoring_checklist_state (
                id, analysis_id, item_id, student_id, is_completed, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(analysis_id, item_id) DO UPDATE SET
                is_completed = excluded.is_completed,
                student_id = excluded.student_id,
                updated_at = excluded.updated_at
            """,
            (f"tchk_{uuid.uuid4().hex[:12]}", aid, iid, str(student_id or "default_student"), 1 if completed else 0, now_iso),
        )
        conn.commit()
        completed_ids = get_completed_checklist_items(aid, conn=conn)
        return {
            "success": True,
            "analysis_id": aid,
            "item_id": iid,
            "completed": bool(completed),
            "completed_item_ids": sorted(completed_ids),
        }
    finally:
        if close_after:
            conn.close()


def _parse_ordered_resume_sections(resume_text: str) -> List[Dict[str, Any]]:
    """Extracts ordered sections with line indices, text bodies, and word counts."""
    raw = (resume_text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw:
        return []

    lines = raw.split("\n")
    found: List[Tuple[int, str, str]] = []
    seen: Set[str] = set()

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or len(stripped) > 65:
            continue
        cleaned = _DECORATOR_PREFIX_RE.sub("", stripped)
        cleaned = _DECORATOR_SUFFIX_RE.sub("", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned or len(cleaned.split()) > 5:
            continue

        for sec_key, pattern in _SECTION_HEADING_PATTERNS:
            if pattern.match(cleaned) and sec_key not in seen:
                seen.add(sec_key)
                found.append((idx, sec_key, stripped))
                break

    sections: List[Dict[str, Any]] = []
    for i, (line_idx, sec_key, raw_heading) in enumerate(found):
        end_idx = found[i + 1][0] if i + 1 < len(found) else len(lines)
        content = "\n".join(lines[line_idx + 1:end_idx]).strip()
        sections.append(
            {
                "key": sec_key,
                "label": SECTION_LABELS.get(sec_key, sec_key.title()),
                "heading": raw_heading,
                "order_index": i,
                "content": content,
                "word_count": len(content.split()),
            }
        )
    return sections


def _keyword_in_text(keyword: str, text_lower: str) -> bool:
    kw = (keyword or "").strip().lower()
    if not kw or not text_lower:
        return False
    plural_suffix = r"s?" if (len(kw) >= 4 and kw[-1].isalpha() and not kw.endswith(("s", "x", "z"))) else ""
    pattern = r"(?<![A-Za-z0-9_+#.])" + re.escape(kw) + plural_suffix + r"(?![A-Za-z0-9_+#.])"
    if re.search(pattern, text_lower):
        return True
    # Handle hyphen/space variants such as "rest api" vs "rest-api"
    alt = kw.replace("-", " ") if "-" in kw else kw.replace(" ", "-")
    if alt != kw:
        alt_pattern = r"(?<![A-Za-z0-9_+#.])" + re.escape(alt) + plural_suffix + r"(?![A-Za-z0-9_+#.])"
        if re.search(alt_pattern, text_lower):
            return True
    return False


def _display_keyword(kw: str) -> str:
    special = {
        "aws": "AWS", "gcp": "GCP", "sql": "SQL", "nosql": "NoSQL", "ci/cd": "CI/CD",
        "jwt": "JWT", "oauth": "OAuth", "rest api": "REST API", "restful api": "RESTful API",
        "nlp": "NLP", "etl": "ETL", "qa": "QA", "sdlc": "SDLC", "mvc": "MVC",
        "c++": "C++", "c#": "C#", "fastapi": "FastAPI", "postgresql": "PostgreSQL",
        "mongodb": "MongoDB", "mysql": "MySQL", "graphql": "GraphQL", "pytorch": "PyTorch",
        "tensorflow": "TensorFlow", "node.js": "Node.js", "typescript": "TypeScript",
        "javascript": "JavaScript", "scikit-learn": "scikit-learn",
    }
    low = kw.strip().lower()
    if low in special:
        return special[low]
    return kw.strip() if any(ch.isupper() for ch in kw) else kw.strip().title()


def _extract_jd_keywords_deterministic(
    job_description: str,
    analysis_results: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Extracts ordered, deduplicated target JD requirements."""
    results = analysis_results or {}
    job_match = results.get("job_match") or results.get("job_compatibility") or {}

    collected: List[str] = []
    seen_lower: Set[str] = set()

    def _add(term: Any) -> None:
        raw = str(term or "").strip()
        if not raw or len(raw) < 2:
            return
        low = raw.lower()
        if low not in seen_lower:
            seen_lower.add(low)
            collected.append(_display_keyword(raw))

    # 1. Include any pre-extracted job match missing/matched skills first
    for field in ("missing_skills", "matched_skills"):
        vals = job_match.get(field) or []
        if isinstance(vals, list):
            for v in vals:
                _add(v)

    # 2. Deterministic JD text scan over curated skill & workflow taxonomies
    jd_lower = (job_description or "").lower()
    if jd_lower.strip():
        taxonomy = list(EXTRA_TECH_TERMS) + sorted(COMMON_TECH_SKILLS) + sorted(PROJECTS_KEYWORDS) + sorted(EXPERIENCE_KEYWORDS)
        for term in taxonomy:
            if _keyword_in_text(term, jd_lower):
                _add(term)

    return collected


def _parse_project_entries(projects_content: str) -> List[Dict[str, Any]]:
    """
    Splits the Projects section text into individual project blocks `(title, body)`.
    Handles blank-line-separated blocks as well as consecutive bullet-headed projects.
    """
    text = (projects_content or "").strip()
    if not text:
        return []

    raw_blocks = re.split(r"\n\s*\n", text)
    entries: List[Dict[str, Any]] = []

    if len(raw_blocks) > 1:
        for block in raw_blocks:
            lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
            if not lines:
                continue
            title = re.sub(r"^[\d.)\-*•]+\s*", "", lines[0]).split("|")[0].strip()[:80]
            entries.append({"title": title or f"Project {len(entries) + 1}", "text": block})
        return entries

    # Single block without blank lines: split on non-bullet lines followed by bullets
    lines = [ln.rstrip() for ln in text.split("\n") if ln.strip()]
    current_title = ""
    current_lines: List[str] = []
    for ln in lines:
        stripped = ln.strip()
        is_bullet = bool(re.match(r"^(?:[-*•●]|\d+[.)])\s+", stripped))
        if not is_bullet and len(stripped) <= 90 and current_lines:
            entries.append({"title": current_title, "text": "\n".join(current_lines)})
            current_title = stripped.split("|")[0].strip()[:80]
            current_lines = [stripped]
        else:
            if not current_title:
                title_clean = re.sub(r"^[\d.)\-*•]+\s*", "", stripped).split("|")[0].strip()[:80]
                current_title = title_clean
            current_lines.append(stripped)

    if current_lines:
        entries.append({"title": current_title or "Project 1", "text": "\n".join(current_lines)})

    return entries


def build_resume_tailoring_checklist(
    resume_text: str,
    job_description: str,
    *,
    analysis_results: Optional[Dict[str, Any]] = None,
    analysis_id: Optional[str] = None,
    completed_item_ids: Optional[Set[str]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """
    Builds a deterministic, priority-ordered checklist of concrete resume edits tailored
    to `job_description`. Returns empty checklist metadata cleanly when input is blank.
    """
    clean_resume = (resume_text or "").strip()
    clean_jd = (job_description or "").strip()

    if not clean_resume or not clean_jd:
        return {
            "has_checklist": False,
            "total_items": 0,
            "completed_count": 0,
            "completion_percentage": 0,
            "matched_keywords": [],
            "missing_keywords": [],
            "items": [],
        }

    if completed_item_ids is None and analysis_id:
        completed_set = get_completed_checklist_items(analysis_id, conn=conn)
    else:
        completed_set = set(completed_item_ids or set())

    resume_lower = clean_resume.lower()
    jd_keywords = _extract_jd_keywords_deterministic(clean_jd, analysis_results=analysis_results)
    matched_keywords: List[str] = []
    missing_keywords: List[str] = []
    for kw in jd_keywords:
        if _keyword_in_text(kw, resume_lower):
            matched_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    sections = _parse_ordered_resume_sections(clean_resume)
    sections_by_key = {s["key"]: s for s in sections}
    candidates: List[Dict[str, Any]] = []

    # 1. Missing JD keywords and exact target section placement
    for kw in missing_keywords[:MAX_KEYWORD_ITEMS]:
        sec_key = suggest_section_for_keyword(kw)
        sec_label = SECTION_LABELS.get(sec_key, "Technical Skills")
        target_label = sec_label if sec_key in sections_by_key else f"{sec_label} (new or existing)"
        candidates.append(
            {
                "id": _stable_item_id("add_keyword", sec_key, kw),
                "action_type": "add_keyword",
                "priority": "high",
                "priority_weight": 1,
                "title": f"Add '{kw}' to {target_label}",
                "target_section": sec_label,
                "keywords": [kw],
                "reason": (
                    f"Required or emphasized by the JD; include '{kw}' naturally in {sec_label} "
                    f"with concrete context."
                ),
            }
        )

    if len(missing_keywords) > MAX_KEYWORD_ITEMS:
        extra_kws = missing_keywords[MAX_KEYWORD_ITEMS:MAX_KEYWORD_ITEMS + 4]
        candidates.append(
            {
                "id": _stable_item_id("add_keyword", "skills", ",".join(extra_kws)),
                "action_type": "add_keyword",
                "priority": "medium",
                "priority_weight": 2,
                "title": f"Incorporate remaining JD keywords ({', '.join(extra_kws)}) in Technical Skills",
                "target_section": "Technical Skills",
                "keywords": extra_kws,
                "reason": "Covers secondary JD tools and terms without overcrowding project bullets.",
            }
        )

    # 2. Matching projects to move up
    projects_sec = sections_by_key.get("projects")
    if projects_sec and projects_sec["content"]:
        project_entries = _parse_project_entries(projects_sec["content"])
        scored_projects: List[Tuple[int, int, str, List[str]]] = []
        for idx, entry in enumerate(project_entries):
            proj_lower = entry["text"].lower()
            hits = [kw for kw in jd_keywords if _keyword_in_text(kw, proj_lower)]
            scored_projects.append((idx, len(hits), entry["title"], hits))

        if len(scored_projects) >= 2:
            first_idx, first_hits, _first_title, _ = scored_projects[0]
            best_entry = max(scored_projects[1:], key=lambda item: (item[1], -item[0]))
            if best_entry[1] > first_hits and best_entry[1] >= 1:
                matched_preview = ", ".join(best_entry[3][:4])
                candidates.append(
                    {
                        "id": _stable_item_id("move_project_up", "projects", best_entry[2]),
                        "action_type": "move_project_up",
                        "priority": "high",
                        "priority_weight": 1,
                        "title": f"Move project '{best_entry[2]}' to the top of Projects",
                        "target_section": "Projects",
                        "keywords": best_entry[3][:4],
                        "reason": f"Matches {best_entry[1]} JD requirement(s) ({matched_preview}) more closely than earlier projects.",
                    }
                )

        # Also check if strong matching Projects section is buried below less relevant sections
        if scored_projects:
            top_proj = max(scored_projects, key=lambda item: item[1])
            proj_order = projects_sec["order_index"]
            exp_sec = sections_by_key.get("experience")
            exp_hits = (
                sum(1 for kw in jd_keywords if _keyword_in_text(kw, exp_sec["content"].lower()))
                if exp_sec
                else 0
            )
            ach_sec = sections_by_key.get("achievements")
            if top_proj[1] >= 2 and (
                (exp_sec and proj_order > exp_sec["order_index"] and top_proj[1] > exp_hits)
                or (ach_sec and proj_order > ach_sec["order_index"])
            ):
                matched_preview = ", ".join(top_proj[3][:3])
                candidates.append(
                    {
                        "id": _stable_item_id("move_project_up", "section_order", top_proj[2]),
                        "action_type": "move_project_up",
                        "priority": "high",
                        "priority_weight": 1,
                        "title": f"Move Projects section higher to highlight '{top_proj[2]}'",
                        "target_section": "Projects",
                        "keywords": top_proj[3][:3],
                        "reason": f"Your project '{top_proj[2]}' directly demonstrates {matched_preview} requested in the JD.",
                    }
                )

    # 3. Overlong or low-relevance sections to shorten
    total_words = len(clean_resume.split())
    shortened_any = False
    for sec in sections:
        sec_key = sec["key"]
        limit_info = SECTION_WORD_LIMITS.get(sec_key)
        if not limit_info:
            continue
        max_words, target_words, label = limit_info
        if sec["word_count"] > max_words:
            shortened_any = True
            sec_hits = sum(1 for kw in jd_keywords if _keyword_in_text(kw, sec["content"].lower()))
            priority_label = "medium" if sec_hits <= 1 else "low"
            priority_num = 2 if sec_hits <= 1 else 3
            candidates.append(
                {
                    "id": _stable_item_id("shorten_section", sec_key, str(max_words)),
                    "action_type": "shorten_section",
                    "priority": priority_label,
                    "priority_weight": priority_num,
                    "title": f"Shorten '{label}' (~{sec['word_count']} words -> under {target_words} words)",
                    "target_section": label,
                    "keywords": [],
                    "reason": (
                        f"Trimming dense or low-relevance details in {label} keeps recruiter attention "
                        f"on role-matching projects and skills."
                    ),
                }
            )

    if not shortened_any and total_words > TOTAL_WORD_SOFT_LIMIT and sections:
        longest_low_match = max(
            sections,
            key=lambda s: (
                s["word_count"]
                - 25 * sum(1 for kw in jd_keywords if _keyword_in_text(kw, s["content"].lower()))
            ),
        )
        if longest_low_match["word_count"] >= 70:
            candidates.append(
                {
                    "id": _stable_item_id("shorten_section", longest_low_match["key"], "total_trim"),
                    "action_type": "shorten_section",
                    "priority": "low",
                    "priority_weight": 3,
                    "title": f"Trim '{longest_low_match['label']}' ({longest_low_match['word_count']} words) to keep resume concise",
                    "target_section": longest_low_match["label"],
                    "keywords": [],
                    "reason": f"Total resume length ({total_words} words) is high; condensing saves space for JD keywords.",
                }
            )

    # 4. Quantify outcomes if project/experience bullets lack metrics
    if len(candidates) < MAX_CHECKLIST_ITEMS:
        impact_text = "\n".join(
            s["content"] for s in sections if s["key"] in ("projects", "experience")
        ) or clean_resume
        if not _METRIC_RE.search(impact_text):
            target_sec = "Projects" if "projects" in sections_by_key else "Work Experience"
            candidates.append(
                {
                    "id": _stable_item_id("quantify_impact", target_sec, "metrics"),
                    "action_type": "quantify_impact",
                    "priority": "medium",
                    "priority_weight": 2,
                    "title": f"Add 1-2 measurable metrics in {target_sec}",
                    "target_section": target_sec,
                    "keywords": [],
                    "reason": "Quantifying impact (latency %, users served, build time saved) strengthens job-match evaluation.",
                }
            )

    # Deterministic priority ordering
    action_rank = {"add_keyword": 0, "move_project_up": 1, "quantify_impact": 2, "shorten_section": 3}
    candidates.sort(
        key=lambda item: (
            item["priority_weight"],
            action_rank.get(item["action_type"], 9),
            item["title"].lower(),
        )
    )
    final_items = candidates[:MAX_CHECKLIST_ITEMS]
    for rank, item in enumerate(final_items, start=1):
        item["priority_rank"] = rank
        item["completed"] = item["id"] in completed_set

    completed_count = sum(1 for item in final_items if item["completed"])
    total_items = len(final_items)
    pct = round((completed_count / total_items) * 100) if total_items else 0

    return {
        "has_checklist": total_items > 0,
        "total_items": total_items,
        "completed_count": completed_count,
        "completion_percentage": pct,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "items": final_items,
    }


def build_tailoring_checklist_for_analysis(
    analysis_record: Dict[str, Any],
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """Builds the tailoring checklist for a stored analysis record with persisted ticks."""
    analysis_id = str(analysis_record.get("id") or "").strip()
    resume_text = get_analysis_resume_text(analysis_record)
    job_description = str(analysis_record.get("job_description") or "").strip()
    results = analysis_record.get("results") if isinstance(analysis_record.get("results"), dict) else {}

    checklist = build_resume_tailoring_checklist(
        resume_text=resume_text,
        job_description=job_description,
        analysis_results=results,
        analysis_id=analysis_id or None,
        conn=conn,
    )
    checklist["resume_text"] = resume_text
    return checklist


def generate_optional_wording_suggestion(
    *,
    action_type: str,
    title: str,
    target_section: str,
    keywords: Optional[List[str]] = None,
    job_description: str = "",
    company_name: str = "this role",
) -> Dict[str, Any]:
    """
    Produces an optional bullet wording suggestion for a checklist edit.
    Uses Gemini only when explicitly configured and available; never blocks or fails
    if AI is absent, falling back to a concise template suggestion.
    """
    kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    kw_phrase = ", ".join(kws[:3]) if kws else "the target stack"

    if action_type == "move_project_up":
        fallback_text = (
            f"Lead bullet under your top project: \"Engineered {kw_phrase} workflows tailored for "
            f"scalable production workloads, improving throughput and reliability by 25%.\""
        )
    elif action_type == "shorten_section":
        fallback_text = (
            f"Keep {target_section} to crisp 1-line highlights directly supporting {company_name}, "
            f"and replace generic coursework or filler with concrete engineering outcomes."
        )
    else:
        fallback_text = (
            f"Suggested bullet for {target_section}: \"Implemented {kw_phrase} integration "
            f"with automated tests and monitoring, cutting manual overhead by 30%.\""
        )

    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        return {"source": "template", "suggestion": fallback_text}

    try:
        import google.genai as genai  # type: ignore
        from utils.llm.gemini_provider import get_gemini_request_timeout, run_with_timeout

        timeout_sec = get_gemini_request_timeout()
        try:
            from google.genai import types  # type: ignore

            client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=int(timeout_sec * 1000)),
            )
        except Exception:
            client = genai.Client(api_key=api_key)

        prompt = (
            f"Give ONE concise resume bullet wording suggestion (max 28 words, no preamble) for:\n"
            f"Edit: {title}\nSection: {target_section}\nKeywords: {kw_phrase}\n"
            f"Role context: {(job_description or company_name)[:400]}"
        )
        resp = run_with_timeout(
            lambda: client.models.generate_content(model="gemini-2.5-flash", contents=prompt),
            timeout_seconds=timeout_sec,
            operation_name="Tailoring Checklist Gemini suggestion",
        )
        text = (getattr(resp, "text", "") or "").strip()
        if text:
            return {"source": "ai", "suggestion": text[:300]}
    except Exception as exc:
        logger.debug(f"Optional AI wording fallback triggered: {exc}")

    return {"source": "template", "suggestion": fallback_text}
