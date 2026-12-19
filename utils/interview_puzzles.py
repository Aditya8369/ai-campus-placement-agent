"""
Interview Logical Puzzles Practice Service (#1950)
==================================================
Manages curated logical interview puzzles (`data/interview_puzzles.json`)
with difficulty levels, progressive hints, worked solutions hidden until
explicitly revealed, and per-student solved-status persistence in SQLite.
"""

from __future__ import annotations

import copy
import json
import logging
import sqlite3
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "interview_puzzles.json"
PROGRESS_TABLE = "interview_puzzle_progress"
SESSION_PROGRESS_KEY = "interview_puzzle_progress"


class InterviewPuzzlesError(Exception):
    """Raised when puzzle data is missing/invalid or a puzzle ID is unknown."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_puzzle_progress_table(conn: sqlite3.Connection) -> None:
    """Create the per-student interview_puzzle_progress table if missing."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS interview_puzzle_progress (
            student_id TEXT NOT NULL,
            puzzle_id TEXT NOT NULL,
            solved INTEGER NOT NULL DEFAULT 0,
            attempted INTEGER NOT NULL DEFAULT 0,
            hints_revealed INTEGER NOT NULL DEFAULT 0,
            solution_revealed INTEGER NOT NULL DEFAULT 0,
            last_attempt TEXT DEFAULT '',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (student_id, puzzle_id)
        )
        """
    )
    conn.commit()


def load_interview_puzzles(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate the curated interview puzzles dataset."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.exists():
        raise InterviewPuzzlesError(f"Interview puzzles file not found: {target}", status_code=500)

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InterviewPuzzlesError(f"Invalid interview puzzles JSON: {exc}", status_code=500) from exc

    puzzles = raw.get("puzzles") if isinstance(raw, dict) else None
    if not isinstance(puzzles, list) or not puzzles:
        raise InterviewPuzzlesError("Puzzles dataset must contain a non-empty 'puzzles' list.", status_code=500)

    for p in puzzles:
        if not isinstance(p, dict) or not p.get("id") or not p.get("title") or not p.get("prompt"):
            raise InterviewPuzzlesError("Each puzzle must define id, title, and prompt.", status_code=500)
        if not isinstance(p.get("hints"), list) or not p["hints"]:
            raise InterviewPuzzlesError(f"Puzzle '{p['id']}' must define at least one hint.", status_code=500)
        sol = p.get("solution")
        if not isinstance(sol, dict) or not sol.get("short_answer") or not sol.get("explanation"):
            raise InterviewPuzzlesError(f"Puzzle '{p['id']}' must define a worked solution.", status_code=500)

    return copy.deepcopy(raw)


def _find_puzzle(puzzle_id: str, data_path: Optional[Path] = None) -> Dict[str, Any]:
    clean_id = str(puzzle_id or "").strip().lower()
    catalog = load_interview_puzzles(data_path=data_path)
    for p in catalog["puzzles"]:
        if str(p["id"]).strip().lower() == clean_id:
            return p
    raise InterviewPuzzlesError(f"Unknown puzzle '{puzzle_id}'.", status_code=404)


def _read_progress_map(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Dict[str, Any]]:
    clean_id = str(student_id or "").strip()
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_puzzle_progress_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                SELECT puzzle_id, solved, attempted, hints_revealed, solution_revealed, last_attempt
                FROM interview_puzzle_progress
                WHERE student_id = ?
                """,
                (clean_id,),
            )
            rows = cursor.fetchall()
            out: Dict[str, Dict[str, Any]] = {}
            for r in rows:
                row_d = dict(r) if isinstance(r, sqlite3.Row) else {
                    "puzzle_id": r[0],
                    "solved": r[1],
                    "attempted": r[2],
                    "hints_revealed": r[3],
                    "solution_revealed": r[4],
                    "last_attempt": r[5],
                }
                pid = str(row_d["puzzle_id"])
                out[pid] = {
                    "solved": bool(row_d["solved"]),
                    "attempted": bool(row_d["attempted"]),
                    "hints_revealed": int(row_d["hints_revealed"] or 0),
                    "solution_revealed": bool(row_d["solution_revealed"]),
                    "last_attempt": str(row_d["last_attempt"] or ""),
                }
            return out
        except Exception as exc:
            logger.debug(f"Could not load puzzle progress for {clean_id}: {exc}")
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, Mapping):
        raw_map = session_store.get(SESSION_PROGRESS_KEY)
        if isinstance(raw_map, dict):
            return copy.deepcopy(raw_map)
    return {}


def _save_puzzle_progress(
    puzzle_id: str,
    updates: Dict[str, Any],
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    existing_map = _read_progress_map(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )
    entry = dict(
        existing_map.get(
            puzzle_id,
            {
                "solved": False,
                "attempted": False,
                "hints_revealed": 0,
                "solution_revealed": False,
                "last_attempt": "",
            },
        )
    )
    entry.update(updates)

    clean_id = str(student_id or "").strip()
    persisted_to_db = False
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_puzzle_progress_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                INSERT INTO interview_puzzle_progress
                (student_id, puzzle_id, solved, attempted, hints_revealed, solution_revealed, last_attempt, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id, puzzle_id) DO UPDATE SET
                    solved = excluded.solved,
                    attempted = excluded.attempted,
                    hints_revealed = excluded.hints_revealed,
                    solution_revealed = excluded.solution_revealed,
                    last_attempt = excluded.last_attempt,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    clean_id,
                    puzzle_id,
                    1 if entry["solved"] else 0,
                    1 if entry["attempted"] else 0,
                    int(entry["hints_revealed"]),
                    1 if entry["solution_revealed"] else 0,
                    str(entry.get("last_attempt") or "")[:1000],
                ),
            )
            db_conn.commit()
            persisted_to_db = True
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, MutableMapping):
        next_map = dict(existing_map)
        next_map[puzzle_id] = dict(entry)
        session_store[SESSION_PROGRESS_KEY] = next_map

    return {"progress": entry, "persisted_to_db": persisted_to_db}


def get_puzzles_for_student(
    difficulty: str = "",
    category: str = "",
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Return curated puzzles filtered optionally by difficulty/category.
    Solutions are strictly hidden (`solution=None`, `solution_hidden=True`)
    so answers are never leaked before the student reveals them.
    """
    catalog = load_interview_puzzles(data_path=data_path)
    progress_map = _read_progress_map(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )

    diff_filter = str(difficulty or "").strip().lower()
    cat_filter = str(category or "").strip().lower()

    by_diff = {
        "Easy": {"total": 0, "solved": 0},
        "Medium": {"total": 0, "solved": 0},
        "Hard": {"total": 0, "solved": 0},
    }
    solved_total = 0
    all_puzzles = catalog["puzzles"]
    categories = sorted({str(p.get("category") or "General") for p in all_puzzles})

    visible_list: List[Dict[str, Any]] = []
    for p in all_puzzles:
        pid = p["id"]
        diff_label = str(p.get("difficulty") or "Medium")
        prog = progress_map.get(pid, {})
        is_solved = bool(prog.get("solved", False))
        if diff_label in by_diff:
            by_diff[diff_label]["total"] += 1
            if is_solved:
                by_diff[diff_label]["solved"] += 1
        if is_solved:
            solved_total += 1

        if diff_filter and diff_filter != "all" and diff_label.lower() != diff_filter:
            continue
        if cat_filter and cat_filter != "all" and str(p.get("category") or "").lower() != cat_filter:
            continue

        total_hints = len(p.get("hints", []))
        hints_revealed = min(total_hints, int(prog.get("hints_revealed", 0) or 0))
        visible_list.append({
            "id": pid,
            "title": p["title"],
            "difficulty": diff_label,
            "category": p.get("category", "Logic"),
            "prompt": p["prompt"],
            "hint_count": total_hints,
            "hints_revealed": hints_revealed,
            "revealed_hints": list(p["hints"][:hints_revealed]),
            "solved": is_solved,
            "attempted": bool(prog.get("attempted", False)),
            "last_attempt": str(prog.get("last_attempt") or ""),
            "solution_hidden": True,
            "solution": None,
        })

    return {
        "last_reviewed": catalog.get("last_reviewed", ""),
        "puzzles": visible_list,
        "categories": categories,
        "summary": {
            "total_puzzles": len(all_puzzles),
            "filtered_count": len(visible_list),
            "solved_count": solved_total,
            "by_difficulty": by_diff,
        },
    }


def get_progressive_hint(
    puzzle_id: str,
    hint_index: Optional[int] = None,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Reveal the next (or indexed) progressive hint without exposing the solution."""
    puzzle = _find_puzzle(puzzle_id, data_path=data_path)
    hints = list(puzzle["hints"])
    prog_map = _read_progress_map(student_id=student_id, session_store=session_store, conn=conn)
    prev_revealed = int(prog_map.get(puzzle["id"], {}).get("hints_revealed", 0) or 0)

    if hint_index is None:
        idx = min(len(hints) - 1, prev_revealed)
    else:
        try:
            idx = int(hint_index)
        except (ValueError, TypeError):
            idx = prev_revealed
        idx = max(0, min(len(hints) - 1, idx))

    next_revealed_count = max(prev_revealed, idx + 1)
    _save_puzzle_progress(
        puzzle["id"],
        {"hints_revealed": next_revealed_count},
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )

    return {
        "puzzle_id": puzzle["id"],
        "hint_index": idx,
        "hint": hints[idx],
        "hints_revealed": next_revealed_count,
        "total_hints": len(hints),
        "revealed_hints": hints[:next_revealed_count],
        "has_more_hints": next_revealed_count < len(hints),
        "solution_hidden": True,
        "solution": None,
    }


def reveal_puzzle_solution(
    puzzle_id: str,
    attempt_text: str = "",
    reveal: bool = True,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Record a student's puzzle attempt and return the worked solution only when
    `reveal=True`. If `reveal=False`, the solution remains hidden (`None`).
    """
    puzzle = _find_puzzle(puzzle_id, data_path=data_path)
    clean_attempt = str(attempt_text or "").strip()

    updates: Dict[str, Any] = {
        "attempted": True,
        "last_attempt": clean_attempt,
    }
    if reveal:
        updates["solution_revealed"] = True

    _save_puzzle_progress(
        puzzle["id"],
        updates,
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )

    return {
        "puzzle_id": puzzle["id"],
        "attempted": True,
        "solution_hidden": not bool(reveal),
        "solution": copy.deepcopy(puzzle["solution"]) if reveal else None,
    }


def set_puzzle_solved_status(
    puzzle_id: str,
    solved: bool = True,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Persist per-student solved status for a puzzle and return updated summary."""
    puzzle = _find_puzzle(puzzle_id, data_path=data_path)
    is_solved = bool(solved)
    saved = _save_puzzle_progress(
        puzzle["id"],
        {"solved": is_solved, "attempted": True},
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )
    overview = get_puzzles_for_student(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
        data_path=data_path,
    )
    return {
        "puzzle_id": puzzle["id"],
        "solved": is_solved,
        "persisted_to_db": saved["persisted_to_db"],
        "summary": overview["summary"],
    }
