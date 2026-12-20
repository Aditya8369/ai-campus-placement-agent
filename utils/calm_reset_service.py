"""
Stateless Pre-Interview 2-Minute Calm Reset Configuration (#2315).

Provides a purely in-memory, zero-storage pre-interview focus tool featuring:
- A 2-minute (120-second) guided breathing animation cycle with start, pause, and reset.
- A concise 4-item readiness checklist (documents, water, internet check, first-answer outline).
- Screen-reader phase text instructions and prefers-reduced-motion compatibility.
- Strictly zero database, session, cookie, or web-storage persistence.
"""

from __future__ import annotations

from typing import Any, Dict, List

CALM_RESET_DURATION_SECONDS = 120
CALM_RESET_DEFAULT_CYCLES = 8  # 8 * 15s = 120s (2 minutes)

CALM_RESET_PHASES: List[Dict[str, Any]] = [
    {
        "id": "inhale",
        "short_label": "Inhale",
        "instruction": "Inhale gently through your nose for 4 seconds.",
        "seconds": 4,
        "scale": 1.24,
    },
    {
        "id": "hold",
        "short_label": "Hold",
        "instruction": "Hold lightly with relaxed shoulders for 2 seconds.",
        "seconds": 2,
        "scale": 1.24,
    },
    {
        "id": "exhale",
        "short_label": "Exhale",
        "instruction": "Exhale steadily through your mouth for 6 seconds.",
        "seconds": 6,
        "scale": 0.92,
    },
    {
        "id": "rest",
        "short_label": "Rest",
        "instruction": "Pause calmly before the next breath for 3 seconds.",
        "seconds": 3,
        "scale": 0.92,
    },
]

CALM_RESET_CHECKLIST: List[Dict[str, str]] = [
    {
        "id": "documents",
        "title": "Documents ready",
        "detail": "Keep your resume, photo ID, and any academic transcripts or project notes within reach.",
    },
    {
        "id": "water",
        "title": "Water nearby",
        "detail": "Place a glass or bottle of water beside you so you can pause and sip comfortably.",
    },
    {
        "id": "internet",
        "title": "Internet & audio check",
        "detail": "Confirm a stable internet connection, working microphone/camera, charger, and backup hotspot.",
    },
    {
        "id": "first_answer",
        "title": "First-answer outline",
        "detail": "Review a 3-point outline for your opening 'Tell me about yourself' response.",
    },
]

FIRST_ANSWER_OUTLINE_PROMPTS: List[Dict[str, str]] = [
    {"id": "present", "label": "Present (Degree / Current Focus)", "placeholder": "e.g. Final-year CS student building Flask & SQL backends"},
    {"id": "proof", "label": "Key Project or Result", "placeholder": "e.g. Built placement tracker cutting query latency by 40%"},
    {"id": "purpose", "label": "Why This Role", "placeholder": "e.g. Excited to contribute to reliable backend services here"},
]


def get_calm_reset_config() -> Dict[str, Any]:
    """Return immutable-style stateless configuration for the 2-minute calm reset page."""
    cycle_seconds = sum(int(p["seconds"]) for p in CALM_RESET_PHASES)
    return {
        "title": "2-Minute Pre-Interview Calm Reset",
        "subtitle": (
            "Take two quiet minutes right before joining your interview. "
            "No data is stored — checklist ticks and notes stay only in this browser tab."
        ),
        "privacy_notice": "No data is stored on the server, in cookies, or in browser storage.",
        "duration_seconds": CALM_RESET_DURATION_SECONDS,
        "cycles": CALM_RESET_DEFAULT_CYCLES,
        "cycle_seconds": cycle_seconds,
        "phases": CALM_RESET_PHASES,
        "checklist": CALM_RESET_CHECKLIST,
        "first_answer_prompts": FIRST_ANSWER_OUTLINE_PROMPTS,
    }
