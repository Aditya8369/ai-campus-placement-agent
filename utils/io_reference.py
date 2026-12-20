"""Cross-language stdin/stdout reference snippets for coding assessments."""

from __future__ import annotations

from typing import Dict

SNIPPETS: Dict[str, str] = {
    "python": "import sys\ndata = sys.stdin.read().split()",
    "java": "BufferedReader br = new BufferedReader(new InputStreamReader(System.in));",
    "cpp": "ios::sync_with_stdio(false);\ncin.tie(nullptr);",
}


def get_io_snippet(language: str) -> str:
    lang = (language or "").strip().lower()
    if lang not in SNIPPETS:
        raise ValueError(f"Unsupported language: {language}")
    return SNIPPETS[lang]
