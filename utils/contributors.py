"""
Contributor Roster Loader (utils/contributors.py)
=================================================
Parses CONTRIBUTORS.md so the repository roster and the website page cannot
drift apart (#955). Adding a contributor is a one-line edit to that file.
"""

import os
import re
from typing import Dict, List, Optional

ENTRY_RE = re.compile(
    r"^- \[(?P<name>[^\]]+)\]\((?P<profile>https://github\.com/[^/?#]+)/?\)"
    r"(?:\s+-\s+(?P<role>.*))?$"
)

FENCE_RE = re.compile(r"^\s*```")

DEFAULT_ROSTER_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "CONTRIBUTORS.md"
)


def load_contributors(roster_path: Optional[str] = None) -> List[Dict[str, str]]:
    """
    Returns roster entries in the order they appear in CONTRIBUTORS.md, which is
    also the order the website displays them in.

    Fenced code blocks are skipped so the "How to Add Yourself" template in the
    file is not mistaken for a real contributor.
    """
    path = roster_path or DEFAULT_ROSTER_PATH
    contributors: List[Dict[str, str]] = []
    seen_profiles = set()
    inside_fence = False

    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            if FENCE_RE.match(line):
                inside_fence = not inside_fence
                continue
            if inside_fence:
                continue

            match = ENTRY_RE.match(line.strip())
            if not match:
                continue

            profile = match.group("profile")
            if profile in seen_profiles:
                continue
            seen_profiles.add(profile)

            contributors.append(
                {
                    "name": match.group("name").strip(),
                    "profile": profile,
                    "username": profile.rsplit("/", 1)[-1],
                    "role": (match.group("role") or "").strip(),
                }
            )

    return contributors
