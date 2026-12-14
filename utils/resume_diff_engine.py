import difflib
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from config import Config

TRACKED_RESUME_KEYWORDS = frozenset(
    {
        "python",
        "java",
        "c++",
        "c#",
        "javascript",
        "typescript",
        "go",
        "rust",
        "sql",
        "mysql",
        "postgresql",
        "mongodb",
        "redis",
        "react",
        "next.js",
        "angular",
        "node.js",
        "express",
        "flask",
        "fastapi",
        "django",
        "spring boot",
        "docker",
        "kubernetes",
        "aws",
        "gcp",
        "azure",
        "git",
        "ci/cd",
        "github actions",
        "linux",
        "rest",
        "graphql",
        "grpc",
        "microservices",
        "tensorflow",
        "pytorch",
        "scikit-learn",
        "pandas",
        "numpy",
        "system design",
        "unit testing",
        "pytest",
    }
)

QUANTIFIED_IMPACT_RE = re.compile(
    r"(\b\d+(?:\.\d+)?\s*%|\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:x|ms|s|sec|mins|hours|users|requests|qps|rps|records|mb|gb)\b|\$\s*\d+|\₹\s*\d+)",
    re.IGNORECASE,
)


class ResumeDiffError(Exception):
    """Raised when resume version storage or comparison inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def get_resume_versions_db_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_db = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(target_db) or ".", exist_ok=True)
    conn = sqlite3.connect(target_db)
    conn.row_factory = sqlite3.Row

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS resume_versions (
            id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            version_label TEXT NOT NULL,
            target_company TEXT NOT NULL DEFAULT '',
            target_role TEXT NOT NULL DEFAULT '',
            resume_text TEXT NOT NULL,
            word_count INTEGER NOT NULL,
            ats_score REAL NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_resume_versions_user ON resume_versions(user_id, created_at)"
    )
    return conn


def extract_resume_keywords(text: str) -> List[str]:
    lowered = (text or "").lower()
    matched: List[str] = []
    for kw in sorted(TRACKED_RESUME_KEYWORDS):
        escaped = re.escape(kw)
        if re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lowered):
            matched.append(kw)
    return matched


def compute_heuristic_resume_score(resume_text: str) -> float:
    """
    Computes a deterministic 0–100 ATS/readiness score when the user does not
    pass an explicit score from an existing analysis run:
      - Standard section coverage (Summary, Skills, Experience, Education, Projects): up to 35 pts
      - Technical keyword density: up to 30 pts
      - Quantified impact metrics (%, latency, scale): up to 20 pts
      - Scannable word-count window (180–750 words): up to 15 pts
    """
    text = (resume_text or "").strip()
    lowered = text.lower()
    words = [w for w in text.split() if w]
    word_count = len(words)

    sections_found = sum(
        1
        for sec in ("summary", "skills", "experience", "education", "projects")
        if re.search(rf"(?m)^\s*{sec}\b", lowered)
    )
    section_pts = min(35.0, sections_found * 7.0)

    kw_count = len(extract_resume_keywords(text))
    kw_pts = min(30.0, kw_count * 2.5)

    metric_matches = len(QUANTIFIED_IMPACT_RE.findall(text))
    metric_pts = min(20.0, metric_matches * 4.0)

    if 180 <= word_count <= 750:
        length_pts = 15.0
    elif 80 <= word_count < 180:
        length_pts = 9.0
    elif word_count > 750:
        length_pts = 10.0
    else:
        length_pts = 4.0

    return round(min(100.0, section_pts + kw_pts + metric_pts + length_pts), 1)


def _serialize_version_row(row: sqlite3.Row) -> Dict[str, Any]:
    item = dict(row)
    item["keywords"] = extract_resume_keywords(item.get("resume_text") or "")
    item["keyword_count"] = len(item["keywords"])
    return item


def save_resume_version(
    user_id: str,
    payload: Dict[str, Any],
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ResumeDiffError("Invalid resume version payload.")

    version_label = str(payload.get("version_label") or "").strip()
    if not version_label:
        raise ResumeDiffError("Version label is required (e.g., 'v1 - Baseline' or 'v2 - Tailored for Google').")

    resume_text = str(payload.get("resume_text") or "").replace("\r\n", "\n").strip()
    if len(resume_text) < 30:
        raise ResumeDiffError("Resume text must contain at least 30 characters.")

    raw_score = payload.get("ats_score")
    if raw_score is not None and str(raw_score).strip() != "":
        try:
            score_val = float(raw_score)
        except (TypeError, ValueError) as exc:
            raise ResumeDiffError("ATS score must be a numeric value between 0 and 100.") from exc
        if not (0.0 <= score_val <= 100.0):
            raise ResumeDiffError("ATS score must be between 0 and 100.")
        ats_score = round(score_val, 1)
    else:
        ats_score = compute_heuristic_resume_score(resume_text)

    word_count = len([w for w in resume_text.split() if w])
    target_company = str(payload.get("target_company") or "").strip()[:120]
    target_role = str(payload.get("target_role") or "").strip()[:120]
    notes = str(payload.get("notes") or "").strip()[:1000]

    version_id = f"rev-{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()

    conn = get_resume_versions_db_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO resume_versions (
                id, user_id, version_label, target_company, target_role,
                resume_text, word_count, ats_score, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                version_id,
                user_id,
                version_label[:120],
                target_company,
                target_role,
                resume_text[:20000],
                word_count,
                ats_score,
                notes,
                now_iso,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM resume_versions WHERE id = ? AND user_id = ?",
            (version_id, user_id),
        ).fetchone()
        return _serialize_version_row(row)
    finally:
        conn.close()


def list_resume_versions(
    user_id: str,
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conn = get_resume_versions_db_connection(db_path)
    try:
        rows = conn.execute(
            """
            SELECT * FROM resume_versions
            WHERE user_id = ?
            ORDER BY created_at ASC
            """,
            (user_id,),
        ).fetchall()
        return [_serialize_version_row(r) for r in rows]
    finally:
        conn.close()


def delete_resume_version(
    user_id: str,
    version_id: str,
    db_path: Optional[str] = None,
) -> bool:
    conn = get_resume_versions_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM resume_versions WHERE id = ? AND user_id = ?",
            (version_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def compare_resume_versions(
    user_id: str,
    base_version_id: str,
    target_version_id: str,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compares any two saved resume revisions (`base_version_id` -> `target_version_id`)
    and computes:
      - Side-by-side line diff rows (`equal`, `added`, `removed`, `modified`)
      - Added & removed line counts
      - Newly gained keywords and dropped keywords
      - Word-count delta
      - ATS / readiness score delta
    """
    clean_base_id = (base_version_id or "").strip()
    clean_target_id = (target_version_id or "").strip()
    if not clean_base_id or not clean_target_id:
        raise ResumeDiffError("Both 'base_version_id' and 'target_version_id' are required.")

    conn = get_resume_versions_db_connection(db_path)
    try:
        base_row = conn.execute(
            "SELECT * FROM resume_versions WHERE id = ? AND user_id = ?",
            (clean_base_id, user_id),
        ).fetchone()
        target_row = conn.execute(
            "SELECT * FROM resume_versions WHERE id = ? AND user_id = ?",
            (clean_target_id, user_id),
        ).fetchone()
    finally:
        conn.close()

    if not base_row:
        raise ResumeDiffError("Base resume revision not found.", status_code=404)
    if not target_row:
        raise ResumeDiffError("Target resume revision not found.", status_code=404)

    base = _serialize_version_row(base_row)
    target = _serialize_version_row(target_row)

    base_lines = base["resume_text"].splitlines()
    target_lines = target["resume_text"].splitlines()

    matcher = difflib.SequenceMatcher(None, base_lines, target_lines)
    split_rows: List[Dict[str, Any]] = []
    added_lines_count = 0
    removed_lines_count = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                split_rows.append(
                    {
                        "type": "equal",
                        "base_line_num": i1 + offset + 1,
                        "base_text": base_lines[i1 + offset],
                        "target_line_num": j1 + offset + 1,
                        "target_text": target_lines[j1 + offset],
                    }
                )
        elif tag == "delete":
            for offset in range(i2 - i1):
                removed_lines_count += 1
                split_rows.append(
                    {
                        "type": "removed",
                        "base_line_num": i1 + offset + 1,
                        "base_text": base_lines[i1 + offset],
                        "target_line_num": None,
                        "target_text": "",
                    }
                )
        elif tag == "insert":
            for offset in range(j2 - j1):
                added_lines_count += 1
                split_rows.append(
                    {
                        "type": "added",
                        "base_line_num": None,
                        "base_text": "",
                        "target_line_num": j1 + offset + 1,
                        "target_text": target_lines[j1 + offset],
                    }
                )
        elif tag == "replace":
            span = max(i2 - i1, j2 - j1)
            for offset in range(span):
                has_left = (i1 + offset) < i2
                has_right = (j1 + offset) < j2
                if has_left:
                    removed_lines_count += 1
                if has_right:
                    added_lines_count += 1
                split_rows.append(
                    {
                        "type": "modified" if (has_left and has_right) else ("removed" if has_left else "added"),
                        "base_line_num": (i1 + offset + 1) if has_left else None,
                        "base_text": base_lines[i1 + offset] if has_left else "",
                        "target_line_num": (j1 + offset + 1) if has_right else None,
                        "target_text": target_lines[j1 + offset] if has_right else "",
                    }
                )

    base_kw_set = set(base["keywords"])
    target_kw_set = set(target["keywords"])
    gained_keywords = sorted(target_kw_set - base_kw_set)
    lost_keywords = sorted(base_kw_set - target_kw_set)

    word_count_delta = int(target["word_count"]) - int(base["word_count"])
    score_delta = round(float(target["ats_score"]) - float(base["ats_score"]), 1)

    return {
        "base_version": {
            "id": base["id"],
            "version_label": base["version_label"],
            "target_company": base["target_company"],
            "target_role": base["target_role"],
            "word_count": base["word_count"],
            "ats_score": base["ats_score"],
            "created_at": base["created_at"],
        },
        "target_version": {
            "id": target["id"],
            "version_label": target["version_label"],
            "target_company": target["target_company"],
            "target_role": target["target_role"],
            "word_count": target["word_count"],
            "ats_score": target["ats_score"],
            "created_at": target["created_at"],
        },
        "metrics": {
            "score_delta": score_delta,
            "score_delta_formatted": f"{score_delta:+.1f}",
            "word_count_delta": word_count_delta,
            "word_count_delta_formatted": f"{word_count_delta:+d}",
            "added_lines": added_lines_count,
            "removed_lines": removed_lines_count,
            "gained_keywords": gained_keywords,
            "lost_keywords": lost_keywords,
        },
        "split_diff_rows": split_rows,
    }
