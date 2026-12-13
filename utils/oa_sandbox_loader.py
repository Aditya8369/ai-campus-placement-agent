"""
OA Coding Sandbox Problem Loader (utils/oa_sandbox_loader.py)
=============================================================
Loads starter problems and visible/hidden test cases from
data/oa_coding_problems.json. Never executes any user code on the server.
"""

import json
import os
from typing import Any, Dict, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OA_PROBLEMS_PATH = os.path.join(BASE_DIR, "data", "oa_coding_problems.json")


def load_oa_problems(data_path: Optional[str] = None) -> Dict[str, Any]:
    """Load starter OA coding problems and test cases from JSON data file."""
    target_path = data_path or DEFAULT_OA_PROBLEMS_PATH
    with open(target_path, "r", encoding="utf-8") as fh:
        payload = json.load(fh)
    return {
        "language": payload.get("language", "javascript"),
        "default_time_limit_ms": int(payload.get("default_time_limit_ms", 1500)),
        "problems": list(payload.get("problems") or []),
    }
