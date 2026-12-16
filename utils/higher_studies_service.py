"""
Higher Studies vs. Placement Comparison & Exam Prep Service (#1946).

Loads curated comparison data (MS, MBA, GATE, and Campus Placements) with a
`last_reviewed` date, evaluates a short goal-comparison questionnaire, builds
multi-path overviews/timelines/checklists, and links relevant checklist items
into the Weekly Study Planner without altering existing placement flows.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from utils.study_planner_engine import (
    DAYS_OF_WEEK,
    PREP_TRACKS,
    get_study_planner_db_connection,
    get_weekly_study_timetable,
)


DEFAULT_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "higher_studies_paths.json"


class HigherStudiesDataError(ValueError):
    """Raised when curated higher-studies data is missing or malformed."""


def load_higher_studies_data(data_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load and validate curated higher-studies comparison data from JSON."""
    target = Path(data_path) if data_path else DEFAULT_DATA_PATH
    if not target.exists():
        raise HigherStudiesDataError(f"Curated data file not found: {target}")

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HigherStudiesDataError(f"Invalid JSON in {target}: {exc}") from exc

    if not isinstance(raw, dict):
        raise HigherStudiesDataError("Higher studies data root must be a JSON object.")

    last_reviewed = str(raw.get("last_reviewed") or "").strip()
    try:
        date.fromisoformat(last_reviewed)
    except ValueError as exc:
        raise HigherStudiesDataError("Invalid or missing ISO last_reviewed date.") from exc

    paths = raw.get("paths")
    if not isinstance(paths, list) or not paths:
        raise HigherStudiesDataError("Curated data must contain a non-empty 'paths' list.")

    seen_ids = set()
    for p in paths:
        if not isinstance(p, dict):
            raise HigherStudiesDataError("Each path entry must be an object.")
        pid = str(p.get("id") or "").strip()
        if not pid or pid in seen_ids:
            raise HigherStudiesDataError(f"Invalid or duplicate path id: {pid!r}")
        seen_ids.add(pid)
        for req_key in ("name", "comparison_metrics", "timeline", "checklist"):
            if req_key not in p:
                raise HigherStudiesDataError(f"Path {pid!r} missing required field {req_key!r}")

    return raw


def evaluate_goal_questionnaire(
    answers: Optional[Dict[str, Any]],
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Score placement vs. MS/MBA/GATE goals from short questionnaire responses."""
    dataset = data or load_higher_studies_data()
    clean = answers if isinstance(answers, dict) else {}

    scores: Dict[str, int] = {str(p["id"]): 0 for p in dataset["paths"]}
    reasons: Dict[str, List[str]] = {str(p["id"]): [] for p in dataset["paths"]}

    def _add(path_id: str, points: int, reason: str) -> None:
        if path_id in scores:
            scores[path_id] += points
            reasons[path_id].append(reason)

    horizon = str(clean.get("primary_horizon") or "").strip()
    if horizon == "immediate_career":
        _add("placement", 4, "Matches immediate full-time engineering income goal.")
    elif horizon == "technical_depth":
        _add("gate", 4, "Directly leads to M.Tech / research specialization and PSUs.")
        _add("ms", 2, "Offers specialized graduate coursework.")
    elif horizon == "global_degree":
        _add("ms", 4, "Targets international graduate degrees and global opportunities.")
    elif horizon == "business_leadership":
        _add("mba", 4, "Aligned with consulting, product, and management careers.")

    prep_style = str(clean.get("prep_style") or "").strip()
    if prep_style == "coding_projects":
        _add("placement", 3, "Rewards DSA fluency, system projects, and coding interviews.")
        _add("ms", 1, "Strong coding projects support MS applications.")
    elif prep_style == "core_engineering_theory":
        _add("gate", 3, "Builds directly on core undergraduate subjects and math.")
    elif prep_style == "profile_sop_essays":
        _add("ms", 3, "Centers on CGPA, SOP storytelling, LORs, and projects.")
    elif prep_style == "quant_verbal_cases":
        _add("mba", 3, "Matches timed Quant/DILR/VARC and WAT/GD/PI rounds.")

    fin = str(clean.get("financial_preference") or "").strip()
    if fin == "earn_first":
        _add("placement", 2, "Provides immediate salary with zero tuition cost.")
    elif fin == "low_cost_stipend":
        _add("gate", 2, "Low exam fee with M.Tech stipend eligibility at IITs/NITs.")
    elif fin == "education_loan_roi":
        _add("ms", 1, "Fits education loan + assistantship ROI planning.")
        _add("mba", 1, "Fits B-school tuition loan + post-MBA ROI.")

    parallel = str(clean.get("parallel_backup") or "").strip() == "parallel_yes"
    if parallel:
        _add("placement", 2, "Included as a parallel safety track while preparing for exams.")

    by_id = {p["id"]: p for p in dataset["paths"]}
    ranked_ids = sorted(scores.keys(), key=lambda pid: (-scores[pid], list(by_id.keys()).index(pid)))

    recommended_paths: List[str] = []
    if ranked_ids:
        top_id = ranked_ids[0]
        recommended_paths.append(top_id)
        if parallel and top_id != "placement" and "placement" in by_id:
            recommended_paths.append("placement")
        elif not parallel and len(ranked_ids) > 1 and scores[ranked_ids[1]] >= max(1, scores[top_id] - 1):
            recommended_paths.append(ranked_ids[1])

    rankings = [
        {
            "id": pid,
            "name": by_id[pid]["name"],
            "short_name": by_id[pid]["short_name"],
            "score": scores[pid],
            "reasons": reasons[pid],
        }
        for pid in ranked_ids
    ]

    return {
        "recommended_paths": recommended_paths,
        "rankings": rankings,
        "parallel_backup_enabled": parallel,
        "last_reviewed": dataset["last_reviewed"],
    }


def compare_selected_paths(
    selected_ids: Optional[Iterable[str]],
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return comparison overview, timelines, and checklists for picked paths."""
    dataset = data or load_higher_studies_data()
    by_id = {str(p["id"]): p for p in dataset["paths"]}

    cleaned_ids: List[str] = []
    for raw_id in selected_ids or []:
        pid = str(raw_id).strip().lower()
        if pid in by_id and pid not in cleaned_ids:
            cleaned_ids.append(pid)

    selected_paths: List[Dict[str, Any]] = []
    planner_ready_items: List[Dict[str, Any]] = []

    for pid in cleaned_ids:
        entry = by_id[pid]
        enriched_checklist: List[Dict[str, Any]] = []
        for item in entry.get("checklist", []):
            track_key = item.get("study_planner_track")
            track_label = PREP_TRACKS[track_key]["label"] if track_key in PREP_TRACKS else ""
            enriched = {
                **item,
                "path_id": pid,
                "path_short_name": entry["short_name"],
                "study_planner_track_label": track_label,
            }
            enriched_checklist.append(enriched)
            if enriched.get("planner_linkable") and track_key in PREP_TRACKS:
                planner_ready_items.append(enriched)

        selected_paths.append(
            {
                **entry,
                "checklist": enriched_checklist,
            }
        )

    comparison_rows = [
        {
            "metric_key": "typical_timeline",
            "metric_label": "Typical Timeline",
            "values": {p["id"]: p["comparison_metrics"]["typical_timeline"] for p in selected_paths},
        },
        {
            "metric_key": "primary_evaluation",
            "metric_label": "Primary Evaluation",
            "values": {p["id"]: p["comparison_metrics"]["primary_evaluation"] for p in selected_paths},
        },
        {
            "metric_key": "financial_profile",
            "metric_label": "Cost & Funding",
            "values": {p["id"]: p["comparison_metrics"]["financial_profile"] for p in selected_paths},
        },
        {
            "metric_key": "parallel_feasibility",
            "metric_label": "Pairing with Placements",
            "values": {p["id"]: p["comparison_metrics"]["parallel_feasibility"] for p in selected_paths},
        },
        {
            "metric_key": "best_fit_for",
            "metric_label": "Best Fit For",
            "values": {p["id"]: p["comparison_metrics"]["best_fit_for"] for p in selected_paths},
        },
    ]

    return {
        "last_reviewed": dataset["last_reviewed"],
        "review_note": dataset.get("review_note", ""),
        "selected_ids": cleaned_ids,
        "selected_count": len(selected_paths),
        "selected_paths": selected_paths,
        "comparison_rows": comparison_rows,
        "planner_ready_items": planner_ready_items,
    }


def link_checklist_to_study_planner(
    user_id: str,
    selected_ids: Iterable[str],
    item_ids: Optional[Iterable[str]] = None,
    db_path: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Append linkable checklist tasks for selected paths into weekly_study_blocks."""
    overview = compare_selected_paths(selected_ids, data=data)
    candidates = overview["planner_ready_items"]

    if item_ids is not None:
        wanted = {str(x).strip() for x in item_ids if str(x).strip()}
        candidates = [c for c in candidates if c["id"] in wanted]

    if not candidates:
        return {
            "added_count": 0,
            "skipped_count": 0,
            "added_items": [],
            "study_planner_url": "/study-planner",
            "timetable": get_weekly_study_timetable(user_id=user_id, db_path=db_path),
        }

    conn = get_study_planner_db_connection(db_path)
    try:
        existing_rows = conn.execute(
            "SELECT topic_title, day_index FROM weekly_study_blocks WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        existing_topics = {str(r["topic_title"]).strip().lower() for r in existing_rows}
        day_counts = {d["index"]: 0 for d in DAYS_OF_WEEK}
        for r in existing_rows:
            d_idx = int(r["day_index"])
            if d_idx in day_counts:
                day_counts[d_idx] += 1

        now_iso = datetime.now(timezone.utc).isoformat()
        added_items: List[Dict[str, Any]] = []
        skipped_count = 0
        rows_to_insert = []

        for item in candidates:
            topic_title = (item.get("suggested_topic") or item["title"]).strip()
            if topic_title.lower() in existing_topics:
                skipped_count += 1
                continue

            track_key = item["study_planner_track"]
            track_label = PREP_TRACKS[track_key]["label"]
            target_day_idx = min(day_counts.keys(), key=lambda idx: (day_counts[idx], idx))
            day_meta = DAYS_OF_WEEK[target_day_idx]
            slot_offset = day_counts[target_day_idx]
            day_counts[target_day_idx] += 1

            base_hour = 10 if day_meta["is_weekend"] else 18
            start_total_mins = min(22 * 60, (base_hour * 60) + (slot_offset * 75))
            end_total_mins = start_total_mins + 60
            start_str = f"{start_total_mins // 60:02d}:{start_total_mins % 60:02d}"
            end_str = f"{end_total_mins // 60:02d}:{end_total_mins % 60:02d}"
            block_id = f"hs-{uuid.uuid4().hex[:12]}"

            rows_to_insert.append(
                (
                    block_id,
                    user_id,
                    day_meta["index"],
                    day_meta["name"],
                    start_str,
                    end_str,
                    60,
                    track_key,
                    track_label,
                    topic_title,
                    0,
                    now_iso,
                )
            )
            existing_topics.add(topic_title.lower())
            added_items.append(
                {
                    "id": block_id,
                    "checklist_item_id": item["id"],
                    "path_id": item["path_id"],
                    "track_key": track_key,
                    "track_label": track_label,
                    "topic_title": topic_title,
                    "day_name": day_meta["name"],
                    "start_time": start_str,
                }
            )

        if rows_to_insert:
            conn.executemany(
                """
                INSERT INTO weekly_study_blocks (
                    id, user_id, day_index, day_name, start_time, end_time,
                    duration_minutes, track_key, track_label, topic_title,
                    completed, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
            conn.commit()
    finally:
        conn.close()

    return {
        "added_count": len(added_items),
        "skipped_count": skipped_count,
        "added_items": added_items,
        "study_planner_url": "/study-planner",
        "timetable": get_weekly_study_timetable(user_id=user_id, db_path=db_path),
    }
