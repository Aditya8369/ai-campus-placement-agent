"""Keyboard command menu (Ctrl+K / Cmd+K) action registry."""

from __future__ import annotations

from typing import Dict, List


COMMAND_MENU_ACTIONS: List[Dict[str, str]] = [
    {"id": "cmd-analyze", "label": "Go to Resume Analyzer", "shortcut": "G A", "url": "/"},
    {"id": "cmd-dashboard", "label": "Go to Dashboard", "shortcut": "G D", "url": "/dashboard"},
    {"id": "cmd-apps", "label": "Go to Applications", "shortcut": "G P", "url": "/applications"},
    {"id": "cmd-interview", "label": "Start Mock Interview", "shortcut": "G I", "url": "/interview"},
    {"id": "cmd-coding", "label": "Open Coding Practice", "shortcut": "G C", "url": "/coding-practice"},
]


def filter_command_menu(query: str) -> List[Dict[str, str]]:
    """Filter keyboard command menu actions by label."""
    q = (query or "").strip().lower()
    if not q:
        return list(COMMAND_MENU_ACTIONS)
    return [cmd for cmd in COMMAND_MENU_ACTIONS if q in cmd["label"].lower()]
