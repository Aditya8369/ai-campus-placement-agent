"""
Asynchronous One-Way Recorded Interview Rehearsal Config (#1942).

Defines fixed timing (30s prep countdown + 90s recording timer), single-retake
enforcement per question, self-review checklist items, and browser-only privacy
defaults (recordings are never uploaded to the server).
"""

from __future__ import annotations

from typing import Any, Dict, List


PREP_COUNTDOWN_SECONDS = 30
ANSWER_RECORD_SECONDS = 90
MAX_RETAKES_PER_QUESTION = 1
UPLOAD_RECORDINGS_TO_SERVER = False

REHEARSAL_QUESTIONS: List[Dict[str, str]] = [
    {
        "id": "async_intro",
        "category": "Introduction",
        "prompt": "Tell me about yourself and highlight one technical project you are proud of.",
        "tip": "Cover your degree/focus, one concrete project with your role, and what kind of team you want to join.",
    },
    {
        "id": "async_bug_challenge",
        "category": "Problem Solving",
        "prompt": "Describe a difficult technical bug or bottleneck you debugged recently. How did you isolate and fix it?",
        "tip": "Walk through the symptom, how you narrowed down the root cause, the fix, and how you verified it.",
    },
    {
        "id": "async_team_disagreement",
        "category": "Collaboration (STAR)",
        "prompt": "Tell me about a time a teammate and you disagreed on an implementation approach. How did you resolve it?",
        "tip": "Focus on listening, comparing concrete trade-offs, and the final shared outcome.",
    },
    {
        "id": "async_deadline_pressure",
        "category": "Ownership",
        "prompt": "Share a situation where you had to learn a new tool or framework quickly to hit a deadline.",
        "tip": "Explain how you prioritized essentials, tested edge cases, and delivered on time.",
    },
    {
        "id": "async_why_role",
        "category": "Motivation",
        "prompt": "Why are you interested in this role, and what strengths will you bring in your first 90 days?",
        "tip": "Connect two verified skills from your projects to the day-to-day responsibilities of the role.",
    },
]

SELF_REVIEW_CHECKLIST: List[Dict[str, str]] = [
    {
        "id": "review_camera_eye",
        "label": "Looked toward the camera lens while speaking rather than reading notes",
    },
    {
        "id": "review_structure",
        "label": "Gave a clear beginning, concrete middle example, and measurable ending",
    },
    {
        "id": "review_pacing",
        "label": "Spoke at a steady, audible pace without rushing the final 15 seconds",
    },
    {
        "id": "review_audio_frame",
        "label": "Audio sounded clear with centered shoulders and good front lighting",
    },
    {
        "id": "review_time_limit",
        "label": "Finished thoughts cleanly within the 90-second answer window",
    },
]


def get_async_rehearsal_config() -> Dict[str, Any]:
    """Return rehearsal configuration, timing bounds, questions, and checklist."""
    return {
        "title": "Asynchronous One-Way Interview Rehearsal",
        "subtitle": (
            "Practice timed HireVue-style prompts with a 30-second prep countdown, "
            "90-second recording timer, and one retake per question. All video stays in your browser."
        ),
        "prep_seconds": PREP_COUNTDOWN_SECONDS,
        "answer_seconds": ANSWER_RECORD_SECONDS,
        "max_retakes_per_question": MAX_RETAKES_PER_QUESTION,
        "upload_to_server": UPLOAD_RECORDINGS_TO_SERVER,
        "privacy_notice": (
            "Browser-only recording: video and audio stay inside local browser memory "
            "and are never uploaded to the server by default."
        ),
        "questions": REHEARSAL_QUESTIONS,
        "self_review_checklist": SELF_REVIEW_CHECKLIST,
    }
