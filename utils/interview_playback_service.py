"""
Browser-based Mock Interview Playback (utils/interview_playback_service.py)
===========================================================================
Provides playback session data for voice-based mock interviews, allowing students
to review audio recordings with synchronized timestamp navigation, playback speed
options (0.75x, 1x, 1.25x, 1.5x, 2x), transcripts, AI evaluations, and custom personal notes (Issue #817).
"""

from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

# In-memory playback store: _PLAYBACK_SESSIONS[session_id] = session_dict
_PLAYBACK_SESSIONS: Dict[str, Dict[str, Any]] = {}


def register_playback_session(
    session_id: str,
    student_id: str,
    title: str,
    audio_url: Optional[str] = None,
    duration_seconds: int = 180,
    answers: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Registers a mock interview session for audio playback and answer review.
    """
    if not session_id or not student_id:
        return {"success": False, "error": "session_id and student_id are required"}

    formatted_answers = []
    raw_answers = answers or []

    for i, ans in enumerate(raw_answers):
        formatted_answers.append({
            "id": ans.get("id") or f"ans_{i+1}",
            "question": ans.get("question", f"Question {i+1}"),
            "transcript": ans.get("transcript", ""),
            "start_time_seconds": ans.get("start_time_seconds", i * 60),
            "end_time_seconds": ans.get("end_time_seconds", (i + 1) * 60),
            "feedback": ans.get("feedback", "Good communication; consider clarifying edge cases."),
            "score": ans.get("score", 85),
            "personal_notes": ans.get("personal_notes", ""),
        })

    session_obj = {
        "session_id": session_id,
        "student_id": student_id,
        "title": title or "Mock Interview Session",
        "audio_url": audio_url or f"/static/audio/sessions/{session_id}.mp3",
        "duration_seconds": duration_seconds,
        "supported_playback_speeds": [0.75, 1.0, 1.25, 1.5, 2.0],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "answers": formatted_answers,
    }

    _PLAYBACK_SESSIONS[session_id] = session_obj

    return {
        "success": True,
        "message": "Playback session registered successfully",
        "session": session_obj,
    }


def get_playback_session(
    session_id: str,
) -> Dict[str, Any]:
    """
    Retrieves playback data, synchronized timestamps, transcript, and notes.
    """
    session_obj = _PLAYBACK_SESSIONS.get(session_id)
    if not session_obj:
        return {"success": False, "error": f"Playback session '{session_id}' not found"}

    return {
        "success": True,
        "session": session_obj,
    }


def update_answer_personal_notes(
    session_id: str,
    answer_id: str,
    notes: str,
) -> Dict[str, Any]:
    """
    Adds or updates personal notes on a specific answer in the playback session.
    """
    session_obj = _PLAYBACK_SESSIONS.get(session_id)
    if not session_obj:
        return {"success": False, "error": "Session not found"}

    for ans in session_obj["answers"]:
        if ans["id"] == answer_id:
            ans["personal_notes"] = notes
            ans["notes_updated_at"] = datetime.now(timezone.utc).isoformat()
            return {
                "success": True,
                "message": "Personal notes updated successfully",
                "answer": ans,
            }

    return {"success": False, "error": f"Answer '{answer_id}' not found in session"}
