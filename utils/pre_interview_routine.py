"""
Pre-Interview Calm Routine & 5-Minute Day-Of Checklist (#1945).

Provides a brief, non-medical preparation routine (<= 5 minutes) combining a
timed box-breathing counter, practical self-talk prompts, posture/setup
reminders, a 5-minute day-of checklist, and campus counselling contact info.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from utils.rejection_reflection_service import DEFAULT_DISCLAIMER, load_support_contacts


MAX_ROUTINE_SECONDS = 300

NON_MEDICAL_NOTE = (
    "This routine shares practical preparation and focus habits for interview readiness. "
    "It is not medical advice, therapy, or mental-health care. If persistent stress is "
    "affecting your daily life or studies, consider speaking with your campus counselling "
    "center or another qualified support service."
)

BREATHING_PHASES: List[Dict[str, Any]] = [
    {"id": "inhale", "label": "Inhale slowly through your nose", "short_label": "Inhale", "seconds": 4},
    {"id": "hold", "label": "Hold gently without tensing shoulders", "short_label": "Hold", "seconds": 4},
    {"id": "exhale", "label": "Exhale steadily through your mouth", "short_label": "Exhale", "seconds": 4},
    {"id": "rest", "label": "Pause naturally before the next breath", "short_label": "Rest", "seconds": 4},
]

DEFAULT_BREATHING_CYCLES = 4  # 4 * 16s = 64 seconds

ROUTINE_STEPS: List[Dict[str, Any]] = [
    {
        "id": "breathing_reset",
        "step_number": 1,
        "title": "Timed Breathing Reset",
        "duration_seconds": 64,
        "summary": "Four slow 4-4-4-4 breathing cycles (64 seconds total) to settle your speaking pace.",
    },
    {
        "id": "positive_self_talk",
        "step_number": 2,
        "title": "Grounded Self-Talk Prompt",
        "duration_seconds": 86,
        "summary": "Pick one realistic reminder about how you solve problems and communicate clearly.",
    },
    {
        "id": "posture_and_setup",
        "step_number": 3,
        "title": "Posture & Desk Setup Reminder",
        "duration_seconds": 90,
        "summary": "Check posture, hydration, quiet notifications, and keep your notes and resume handy.",
    },
]

SELF_TALK_PROMPTS: List[Dict[str, str]] = [
    {
        "id": "prompt_process",
        "title": "Focus on your thought process",
        "text": "I do not need instant perfection; interviewers care how I break down a question step by step.",
    },
    {
        "id": "prompt_conversation",
        "title": "Treat it as a technical conversation",
        "text": "This interview is a structured conversation about projects I already built and skills I practiced.",
    },
    {
        "id": "prompt_pause",
        "title": "Give yourself permission to pause",
        "text": "Taking two quiet seconds to think before answering helps me sound clear and composed.",
    },
    {
        "id": "prompt_effort",
        "title": "Let go of the outcome for 45 minutes",
        "text": "My job right now is just the current question in front of me, one detail at a time.",
    },
]

POSTURE_AND_SETUP_REMINDERS: List[Dict[str, str]] = [
    {
        "id": "posture_shoulders",
        "label": "Relax your shoulders and sit upright",
        "detail": "Keep both feet grounded and drop your shoulders away from your ears so your voice stays steady.",
    },
    {
        "id": "posture_eye_level",
        "label": "Raise screen or seat to eye level",
        "detail": "Place your laptop or camera near eye height so you avoid hunching forward.",
    },
    {
        "id": "setup_water_paper",
        "label": "Keep water, pen, and scratchpad ready",
        "detail": "Put a glass of water nearby and keep blank paper within reach for quick diagrams or edge cases.",
    },
    {
        "id": "setup_notifications",
        "label": "Silence phone and desktop alerts",
        "detail": "Turn on Do Not Disturb and close unrelated browser tabs before joining.",
    },
]

DAY_OF_FIVE_MINUTE_CHECKLIST: List[Dict[str, Any]] = [
    {
        "id": "check_breath",
        "title": "Completed 1 minute of steady breathing",
        "minutes": 1,
    },
    {
        "id": "check_self_talk",
        "title": "Picked one grounding self-talk reminder",
        "minutes": 1,
    },
    {
        "id": "check_posture",
        "title": "Adjusted posture, lighting, and camera eye-level",
        "minutes": 1,
    },
    {
        "id": "check_tech_audio",
        "title": "Tested microphone, speaker, power cable, and internet",
        "minutes": 1,
    },
    {
        "id": "check_resume_notes",
        "title": "Opened resume PDF, blank scratchpad, and water",
        "minutes": 1,
    },
]

_MEDICAL_CLAIM_PATTERNS = (
    re.compile(r"\bcure(?:s|d)?\b", re.IGNORECASE),
    re.compile(r"\bdiagnos(?:e|es|ed|is)\b", re.IGNORECASE),
    re.compile(r"\bprescrib(?:e|ed|ing)\b", re.IGNORECASE),
    re.compile(r"\bmedic(?:ation|ine|al\s+treatment)\b", re.IGNORECASE),
    re.compile(r"\b(?:disorder|illness|disease|symptom|remedy|healing)\b", re.IGNORECASE),
    re.compile(r"\bclinical(?:ly)?\s+(?:proven|treats?|reduces?)\b", re.IGNORECASE),
    re.compile(r"\btreat(?:s|ed|ment)?\s+(?:anxiety|depression|stress|panic)\b", re.IGNORECASE),
)


def find_medical_claim_terms(text: str) -> List[str]:
    """Return any disallowed medical-claim terms detected in text (excluding negative disclaimers)."""
    cleaned = re.sub(
        r"not\s+(?:a\s+substitute\s+for\s+[^.]+|medical\s+advice[^.]*)",
        "",
        text or "",
        flags=re.IGNORECASE,
    )
    matches: List[str] = []
    for rx in _MEDICAL_CLAIM_PATTERNS:
        for m in rx.finditer(cleaned):
            matches.append(m.group(0))
    return matches


def get_pre_interview_routine_content(
    support_config_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Return structured 5-minute pre-interview routine and campus counselling info."""
    try:
        support = load_support_contacts(config_path=support_config_path)
    except Exception:
        support = {
            "disclaimer": DEFAULT_DISCLAIMER,
            "contacts": [
                {
                    "name": "Campus Student Counselling Center",
                    "role": "Confidential Academic & Stress Counselling",
                    "availability": "Mon-Fri, 9:00 AM - 5:30 PM",
                    "location": "Student Wellness Block",
                    "phone": "",
                    "email": "counselling@college.edu",
                }
            ],
        }

    total_seconds = sum(int(step["duration_seconds"]) for step in ROUTINE_STEPS)
    cycle_seconds = sum(int(p["seconds"]) for p in BREATHING_PHASES)

    return {
        "title": "5-Minute Pre-Interview Calm Routine",
        "subtitle": (
            "A quick, optional focus routine to settle your breathing, set a practical "
            "mindset, and verify your posture and workspace before an interview."
        ),
        "max_duration_seconds": MAX_ROUTINE_SECONDS,
        "total_duration_seconds": total_seconds,
        "total_duration_minutes": round(total_seconds / 60.0, 1),
        "steps": ROUTINE_STEPS,
        "breathing": {
            "pattern_name": "4-4-4-4 Box Breathing",
            "phases": BREATHING_PHASES,
            "cycle_seconds": cycle_seconds,
            "default_cycles": DEFAULT_BREATHING_CYCLES,
            "default_total_seconds": cycle_seconds * DEFAULT_BREATHING_CYCLES,
        },
        "self_talk_prompts": SELF_TALK_PROMPTS,
        "posture_reminders": POSTURE_AND_SETUP_REMINDERS,
        "day_of_checklist": DAY_OF_FIVE_MINUTE_CHECKLIST,
        "non_medical_note": NON_MEDICAL_NOTE,
        "counselling_support": support,
    }
