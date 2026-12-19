"""Take-home assignment submission checklist helpers."""

from __future__ import annotations

from typing import Dict, Iterable, List

DEFAULT_TAKE_HOME_ITEMS: List[str] = [
    "README includes setup and run instructions",
    "Core requirements verified",
    "Unit tests pass locally",
    "No secrets or API keys committed",
    "Code formatted and linted",
]


def check_take_home_readiness(checked: Iterable[str]) -> Dict[str, object]:
    done = {c.strip() for c in checked if c and c.strip()}
    missing = [i for i in DEFAULT_TAKE_HOME_ITEMS if i not in done]
    return {"ready_to_submit": len(missing) == 0, "missing": missing}
