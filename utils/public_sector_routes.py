"""
Public-Sector Exam Routes Guide & Preparation Checklist Service (#1954)
=======================================================================
Loads curated recruitment overviews for PSU (GATE-based), SSC, and Bank exams
with stages, eligibility, typical subjects, official source links, and
last-reviewed metadata, plus per-student preparation checklist persistence.
"""

from __future__ import annotations

import copy
import json
import logging
import sqlite3
from collections.abc import Mapping, MutableMapping
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "public_sector_routes.json"
CHECKLIST_TABLE = "public_sector_checklist_progress"
SESSION_CHECKLIST_KEY = "public_sector_checklist_state"

_REQUIRED_ROUTE_KEYS = (
    "id",
    "name",
    "stages",
    "eligibility",
    "subjects",
    "checklist",
    "official_sources",
)


class PublicSectorRoutesError(Exception):
    """Raised when public-sector guide data is invalid or a checklist update fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_connection() -> sqlite3.Connection:
    from utils.database import get_db_connection

    return get_db_connection()


def ensure_public_sector_checklist_table(conn: sqlite3.Connection) -> None:
    """Create the per-student public-sector checklist progress table if missing."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS public_sector_checklist_progress (
            student_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            route_id TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (student_id, item_id)
        )
        """
    )
    conn.commit()


def load_public_sector_routes(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate the curated public-sector recruitment routes JSON dataset."""
    target_path = Path(data_path) if data_path else DATA_FILE_PATH
    if not target_path.exists():
        raise PublicSectorRoutesError(
            f"Public-sector routes data file not found: {target_path}", status_code=500
        )

    try:
        raw = json.loads(target_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PublicSectorRoutesError(
            f"Invalid public-sector routes JSON: {exc}", status_code=500
        ) from exc

    if not isinstance(raw, dict):
        raise PublicSectorRoutesError("Public-sector routes payload must be a JSON object.", status_code=500)

    last_reviewed = str(raw.get("last_reviewed") or "").strip()
    source_notice = str(raw.get("source_of_truth_notice") or "").strip()
    routes = raw.get("routes")

    if not last_reviewed or not source_notice or not isinstance(routes, list) or not routes:
        raise PublicSectorRoutesError(
            "Public-sector routes data must define last_reviewed, source_of_truth_notice, and routes.",
            status_code=500,
        )

    for route in routes:
        if not isinstance(route, dict):
            raise PublicSectorRoutesError("Each route entry must be a JSON object.", status_code=500)
        for key in _REQUIRED_ROUTE_KEYS:
            if not route.get(key):
                raise PublicSectorRoutesError(
                    f"Route '{route.get('id', 'unknown')}' is missing required field '{key}'.",
                    status_code=500,
                )

    return copy.deepcopy(raw)


def _index_checklist_items(guide: Dict[str, Any]) -> Dict[str, str]:
    """Return mapping of checklist item_id -> route_id."""
    item_to_route: Dict[str, str] = {}
    for route in guide.get("routes", []):
        route_id = str(route.get("id") or "").strip()
        for item in route.get("checklist", []):
            item_id = str(item.get("id") or "").strip()
            if item_id:
                item_to_route[item_id] = route_id
    return item_to_route


def _read_checked_item_ids(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Set[str]:
    clean_id = str(student_id or "").strip()
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_public_sector_checklist_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                "SELECT item_id FROM public_sector_checklist_progress WHERE student_id = ? AND completed = 1",
                (clean_id,),
            )
            rows = cursor.fetchall()
            return {
                str(r["item_id"] if isinstance(r, sqlite3.Row) else r[0])
                for r in rows
            }
        except Exception as exc:
            logger.debug(f"Could not load public sector checklist state for {clean_id}: {exc}")
        finally:
            if owns_conn and db_conn is not None:
                try:
                    db_conn.close()
                except Exception:
                    pass

    if isinstance(session_store, Mapping):
        raw_ids = session_store.get(SESSION_CHECKLIST_KEY)
        if isinstance(raw_ids, list):
            return {str(x).strip() for x in raw_ids if str(x).strip()}
    return set()


def get_student_public_sector_state(
    student_id: Optional[str] = None,
    session_store: Optional[Mapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Return curated public-sector routes annotated with per-student checklist completion."""
    guide = load_public_sector_routes(data_path=data_path)
    checked_ids = _read_checked_item_ids(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )

    total_items = 0
    total_completed = 0
    enriched_routes: List[Dict[str, Any]] = []

    for route in guide["routes"]:
        route_copy = dict(route)
        checklist_items: List[Dict[str, Any]] = []
        route_done = 0
        for item in route.get("checklist", []):
            item_id = str(item.get("id") or "").strip()
            is_done = item_id in checked_ids
            if is_done:
                route_done += 1
            checklist_items.append({**item, "completed": is_done})

        total_items += len(checklist_items)
        total_completed += route_done
        route_copy["checklist"] = checklist_items
        route_copy["completed_count"] = route_done
        route_copy["total_count"] = len(checklist_items)
        route_copy["progress_pct"] = (
            int(round((route_done / len(checklist_items)) * 100)) if checklist_items else 0
        )
        enriched_routes.append(route_copy)

    return {
        "last_reviewed": guide["last_reviewed"],
        "source_of_truth_notice": guide["source_of_truth_notice"],
        "routes": enriched_routes,
        "checked_item_ids": sorted(checked_ids),
        "summary": {
            "routes_count": len(enriched_routes),
            "completed_count": total_completed,
            "total_count": total_items,
            "progress_pct": int(round((total_completed / total_items) * 100)) if total_items else 0,
        },
    }


def toggle_public_sector_checklist_item(
    item_id: str,
    completed: Optional[bool] = None,
    student_id: Optional[str] = None,
    session_store: Optional[MutableMapping[str, Any]] = None,
    conn: Optional[sqlite3.Connection] = None,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Toggle or set a preparation checklist item for a student or session."""
    clean_item_id = str(item_id or "").strip()
    guide = load_public_sector_routes(data_path=data_path)
    item_to_route = _index_checklist_items(guide)
    if clean_item_id not in item_to_route:
        raise PublicSectorRoutesError(
            f"Unknown checklist item '{clean_item_id}'.", status_code=400
        )

    route_id = item_to_route[clean_item_id]
    current_checked = _read_checked_item_ids(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
    )
    new_state = (not (clean_item_id in current_checked)) if completed is None else bool(completed)

    clean_id = str(student_id or "").strip()
    persisted_to_db = False
    if clean_id:
        owns_conn = conn is None
        db_conn = conn or _get_connection()
        try:
            ensure_public_sector_checklist_table(db_conn)
            cursor = db_conn.cursor()
            cursor.execute(
                """
                INSERT INTO public_sector_checklist_progress (student_id, item_id, route_id, completed, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(student_id, item_id) DO UPDATE SET
                    route_id = excluded.route_id,
                    completed = excluded.completed,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (clean_id, clean_item_id, route_id, 1 if new_state else 0),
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
        updated_set = set(current_checked)
        if new_state:
            updated_set.add(clean_item_id)
        else:
            updated_set.discard(clean_item_id)
        session_store[SESSION_CHECKLIST_KEY] = sorted(updated_set)

    state = get_student_public_sector_state(
        student_id=student_id,
        session_store=session_store,
        conn=conn,
        data_path=data_path,
    )
    return {
        "item_id": clean_item_id,
        "route_id": route_id,
        "completed": new_state,
        "persisted_to_db": persisted_to_db,
        "state": state,
    }
