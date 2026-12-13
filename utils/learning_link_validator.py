"""
Learning-Resource Link Validator (utils/learning_link_validator.py)
===================================================================
Validates AI-generated learning-resource URLs before displaying them to
students, blocking unsafe schemes (`javascript:`, `data:`, `file:`) and
local/private network hosts (#1577).
"""

import urllib.parse
from typing import Any, Dict, List

ALLOWED_SCHEMES = {"https", "http"}
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


def is_valid_learning_url(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return False
    host = (parsed.hostname or "").lower()
    if not host or host in BLOCKED_HOSTS or host.endswith(".local"):
        return False
    return True


def filter_learning_resources(resources: List[Dict[str, Any]]) -> Dict[str, Any]:
    valid: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []

    for item in resources or []:
        url = item.get("url", "")
        if is_valid_learning_url(url):
            valid.append(dict(item))
        else:
            rejected.append({
                "title": item.get("title", "Untitled"),
                "url": url,
                "reason": "Blocked unsafe or non-public URL.",
            })

    return {
        "valid_resources": valid,
        "rejected_resources": rejected,
        "valid_count": len(valid),
        "rejected_count": len(rejected),
    }
