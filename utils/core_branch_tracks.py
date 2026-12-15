"""
Core Engineering Branch Tracks Service (#1953)
===============================================
Loads contributor-extensible core engineering branch tracks from
`data/core_branch_tracks.json` (Mechanical, EEE, ECE, Civil, Chemical, etc.)
with branch-specific skills, role profiles, sample interview questions,
and core-company recruitment steps.

Allows students to select a branch track for skill-gap evaluation and
learning roadmaps without affecting existing software-role flows.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "core_branch_tracks.json"

_REQUIRED_TRACK_KEYS = (
    "id",
    "branch_code",
    "name",
    "overview",
    "core_skills",
    "good_to_have_skills",
    "typical_tools",
    "role_profiles",
    "recruitment_steps",
    "sample_interview_questions",
)


class CoreBranchTrackError(Exception):
    """Raised when core branch track data is invalid or a requested track is not found."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_core_branch_tracks_schema(data: Any) -> Tuple[bool, List[str]]:
    """
    Validate the contributor-extensible `core_branch_tracks.json` dataset.
    Returns `(is_valid, errors)`.
    """
    errors: List[str] = []
    if not isinstance(data, dict):
        return False, ["Root JSON must be an object."]

    tracks = data.get("tracks")
    if not isinstance(tracks, list) or len(tracks) == 0:
        return False, ["'tracks' must be a non-empty list."]

    if not str(data.get("last_reviewed") or "").strip():
        errors.append("Root dataset must define a non-empty 'last_reviewed' date.")

    seen_ids: Set[str] = set()
    for idx, entry in enumerate(tracks):
        prefix = f"Track[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: must be a JSON object.")
            continue

        track_id = str(entry.get("id") or "").strip()
        if not track_id or not re.match(r"^[a-z0-9_-]+$", track_id):
            errors.append(f"{prefix}: 'id' must be a non-empty lowercase slug.")
        elif track_id in seen_ids:
            errors.append(f"{prefix}: duplicate track id '{track_id}'.")
        else:
            seen_ids.add(track_id)

        for key in _REQUIRED_TRACK_KEYS:
            val = entry.get(key)
            if val is None or val == "" or val == []:
                errors.append(f"Track '{track_id or idx}': missing or empty required field '{key}'.")

        for list_field in ("core_skills", "good_to_have_skills", "typical_tools"):
            items = entry.get(list_field)
            if items is not None and (
                not isinstance(items, list)
                or any(not isinstance(s, str) or not s.strip() for s in items)
            ):
                errors.append(f"Track '{track_id or idx}': '{list_field}' must be a list of non-empty strings.")

        questions = entry.get("sample_interview_questions")
        if isinstance(questions, list):
            for q_idx, q in enumerate(questions):
                if not isinstance(q, dict) or not str(q.get("question") or "").strip():
                    errors.append(
                        f"Track '{track_id or idx}': sample_interview_questions[{q_idx}] must include 'question'."
                    )

        steps = entry.get("recruitment_steps")
        if isinstance(steps, list):
            for s_idx, st in enumerate(steps):
                if not isinstance(st, dict) or not str(st.get("step") or "").strip():
                    errors.append(
                        f"Track '{track_id or idx}': recruitment_steps[{s_idx}] must include 'step'."
                    )

    return len(errors) == 0, errors


def load_core_branch_tracks(
    data_path: Optional[Path] = None,
    validate: bool = True,
) -> Dict[str, Any]:
    """Load the core engineering branch tracks JSON catalog."""
    target = Path(data_path) if data_path else DATA_FILE_PATH
    if not target.exists():
        raise CoreBranchTrackError(f"Core branch tracks file not found: {target}", status_code=500)

    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CoreBranchTrackError(f"Invalid core branch tracks JSON: {exc}", status_code=500) from exc

    if validate:
        is_valid, errs = validate_core_branch_tracks_schema(raw)
        if not is_valid:
            raise CoreBranchTrackError(
                "Invalid core branch tracks schema: " + "; ".join(errs),
                status_code=500,
            )

    return copy.deepcopy(raw)


def list_branch_tracks(data_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return list of all curated core branch tracks."""
    data = load_core_branch_tracks(data_path=data_path)
    return data.get("tracks", [])


def get_branch_track_by_id(
    track_id: Optional[str],
    data_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Look up a branch track by slug `id`, `branch_code`, or track `name`."""
    if not track_id or not str(track_id).strip():
        return None
    norm = str(track_id).strip().lower()
    tracks = load_core_branch_tracks(data_path=data_path, validate=False).get("tracks", [])
    for track in tracks:
        if str(track.get("id", "")).strip().lower() == norm:
            return track
        if str(track.get("branch_code", "")).strip().lower() == norm:
            return track
        if str(track.get("name", "")).strip().lower() == norm:
            return track
    return None


def _extract_candidate_text_and_tokens(candidate_input: Any) -> Tuple[str, Set[str]]:
    """Normalize skills list, comma-separated text, or resume text for matching."""
    skills: List[str] = []
    raw_text = ""

    if isinstance(candidate_input, dict):
        if isinstance(candidate_input.get("skills"), list):
            skills.extend(str(s).strip() for s in candidate_input["skills"] if str(s).strip())
        resume_txt = str(
            candidate_input.get("extracted_resume_text")
            or candidate_input.get("resume_text")
            or ""
        ).strip()
        raw_text = resume_txt
    elif isinstance(candidate_input, (list, tuple, set)):
        skills.extend(str(s).strip() for s in candidate_input if str(s).strip())
        raw_text = ", ".join(skills)
    elif isinstance(candidate_input, str):
        raw_text = candidate_input.strip()
        if "\n" not in raw_text and len(raw_text) < 400:
            skills.extend(part.strip() for part in raw_text.split(",") if part.strip())

    norm_tokens = {s.lower() for s in skills if s}
    return raw_text.lower(), norm_tokens


def _skill_matches_candidate(skill: str, text_lower: str, tokens_lower: Set[str]) -> bool:
    s_lower = skill.strip().lower()
    if not s_lower:
        return False
    if s_lower in tokens_lower:
        return True
    candidates = [s_lower]
    for piece in re.split(r"[/()&,]+", s_lower):
        p = piece.strip()
        if len(p) >= 3:
            candidates.append(p)
    for cand in candidates:
        if cand in tokens_lower:
            return True
        if text_lower and re.search(r"(?<![a-z0-9])" + re.escape(cand) + r"(?![a-z0-9])", text_lower):
            return True
    return False


def evaluate_branch_track_skill_gap(
    candidate_skills: Any,
    track_id: str,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Compute deterministic skill gaps for a student against a core engineering branch track.
    Weights: core_skills (70%), good_to_have_skills (30%).
    """
    track = get_branch_track_by_id(track_id, data_path=data_path)
    if track is None:
        raise CoreBranchTrackError(f"Unknown core branch track '{track_id}'.", status_code=404)

    text_lower, tokens_lower = _extract_candidate_text_and_tokens(candidate_skills)
    core_skills = list(track.get("core_skills", []))
    good_skills = list(track.get("good_to_have_skills", []))

    matched_core: List[str] = []
    missing_core: List[str] = []
    for skill in core_skills:
        if _skill_matches_candidate(skill, text_lower, tokens_lower):
            matched_core.append(skill)
        else:
            missing_core.append(skill)

    matched_good: List[str] = []
    missing_good: List[str] = []
    for skill in good_skills:
        if _skill_matches_candidate(skill, text_lower, tokens_lower):
            matched_good.append(skill)
        else:
            missing_good.append(skill)

    core_ratio = len(matched_core) / max(len(core_skills), 1)
    good_ratio = len(matched_good) / max(len(good_skills), 1) if good_skills else 1.0
    match_pct = max(0, min(100, round((core_ratio * 70.0) + (good_ratio * 30.0))))

    if match_pct >= 75:
        readiness = "Strong Core Readiness"
    elif match_pct >= 45:
        readiness = "Moderate Core Readiness"
    else:
        readiness = "Foundation Building Needed"

    skill_gaps: List[Dict[str, Any]] = []
    for skill in missing_core:
        skill_gaps.append({
            "skill": skill,
            "importance": "High",
            "priority": "High",
            "difficulty": "Medium",
            "category": "Core Branch Fundamental",
            "learning_time": "2 weeks",
            "learning_resource": f"Standard {track['branch_code']} textbook / NPTEL & lab practice on {skill}",
            "project_suggestion": f"Complete a hands-on {track['branch_code']} mini-project or design calculation applying {skill}.",
        })

    for skill in missing_good:
        skill_gaps.append({
            "skill": skill,
            "importance": "Medium",
            "priority": "Medium",
            "difficulty": "Medium",
            "category": "Tool / Applied Elective",
            "learning_time": "1-2 weeks",
            "learning_resource": f"Guided CAD/CAE/lab workflow tutorial on {skill}",
            "project_suggestion": f"Document a simulation, schematic, or test report using {skill}.",
        })

    return {
        "track_id": track["id"],
        "branch_code": track["branch_code"],
        "track_name": track["name"],
        "match_percentage": match_pct,
        "readiness_verdict": readiness,
        "matched_skills": matched_core + matched_good,
        "missing_skills": missing_core + missing_good,
        "core_matched": matched_core,
        "core_missing": missing_core,
        "good_matched": matched_good,
        "good_missing": missing_good,
        "skill_gaps": skill_gaps,
        "typical_tools": list(track.get("typical_tools", [])),
        "role_profiles": list(track.get("role_profiles", [])),
        "recruitment_steps": list(track.get("recruitment_steps", [])),
        "sample_interview_questions": list(track.get("sample_interview_questions", [])),
    }


def build_branch_track_roadmap(
    candidate_skills: Any,
    track_id: str,
    weeks: int = 6,
    hours_per_week: int = 10,
    role_name: Optional[str] = None,
    simple_english: bool = False,
    data_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Build both the branch-specific skill-gap analysis and a multi-week
    preparation roadmap tailored to the selected core engineering track.
    """
    from agents.roadmap_agent import generate_learning_roadmap

    gap_result = evaluate_branch_track_skill_gap(
        candidate_skills=candidate_skills,
        track_id=track_id,
        data_path=data_path,
    )
    target_role = (
        str(role_name or "").strip()
        or (gap_result["role_profiles"][0]["title"] if gap_result["role_profiles"] else f"{gap_result['track_name']} Engineer")
    )

    roadmap_kwargs: Dict[str, Any] = {
        "missing_skills": gap_result["skill_gaps"],
        "weeks": weeks,
        "hours_per_week": hours_per_week,
        "target_role": target_role,
    }
    if simple_english:
        roadmap_kwargs["simple_english"] = True

    try:
        roadmap = generate_learning_roadmap(**roadmap_kwargs)
    except TypeError:
        roadmap_kwargs.pop("simple_english", None)
        roadmap = generate_learning_roadmap(**roadmap_kwargs)

    return {
        "track_id": gap_result["track_id"],
        "branch_code": gap_result["branch_code"],
        "track_name": gap_result["track_name"],
        "target_role": target_role,
        "skill_gap_analysis": gap_result,
        "roadmap": roadmap,
        "recruitment_steps": gap_result["recruitment_steps"],
        "sample_interview_questions": gap_result["sample_interview_questions"],
        "role_profiles": gap_result["role_profiles"],
    }


def format_branch_track_as_job_description(
    track: Dict[str, Any],
    selected_role_profile: Optional[str] = None,
) -> str:
    """
    Format a core branch track into a structured job description string for
    seamless compatibility with the placement analysis pipeline without altering
    existing software-role templates.
    """
    if not isinstance(track, dict) or not track.get("name"):
        return ""

    role_title = (
        str(selected_role_profile or "").strip()
        or (track["role_profiles"][0]["title"] if track.get("role_profiles") else f"{track['name']} Graduate Engineer Trainee")
    )
    core_bullets = "\n".join(f"- {s}" for s in track.get("core_skills", []))
    good_bullets = "\n".join(f"- {s}" for s in track.get("good_to_have_skills", []))
    tool_bullets = "\n".join(f"- {t}" for t in track.get("typical_tools", []))
    step_bullets = "\n".join(
        f"- {st.get('step')}: {st.get('details')}"
        for st in track.get("recruitment_steps", [])
    )

    return (
        f"Branch Track: {track['name']} ({track.get('branch_code', '')})\n"
        f"Target Role Profile: {role_title}\n"
        f"Overview:\n{track.get('overview', '')}\n\n"
        f"Core Engineering Skills Required:\n{core_bullets}\n\n"
        f"Good-to-Have Skills & Electives:\n{good_bullets}\n\n"
        f"Typical Core Engineering Tools:\n{tool_bullets}\n\n"
        f"Typical Core-Company Recruitment Steps:\n{step_bullets}\n"
    )
