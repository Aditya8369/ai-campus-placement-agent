import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class EdgeCaseLabError(Exception):
    """Raised when edge-case lab data-structure lookup or generation inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_edge_case_catalog(catalog_path: Optional[str] = None) -> Dict[str, Any]:
    path = catalog_path or os.path.join("data", "edge_case_catalog.json")
    if not os.path.exists(path):
        raise EdgeCaseLabError(
            f"Edge-case catalog not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def generate_edge_case_suite(
    data_structure: str = "arrays",
    allow_negatives: bool = True,
    allow_duplicates: bool = True,
    allow_empty: bool = True,
    include_large_scale: bool = True,
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generates a concrete OA pre-submit checklist and copy-paste test-vector suite
    for the requested data structure (`arrays`, `strings`, `linked_lists`, `trees`,
    `graphs`, `dp`, `binary_search`) filtered by problem constraint flags.
    """
    catalog = load_edge_case_catalog(catalog_path)
    structures: Dict[str, Dict[str, Any]] = catalog.get("data_structures", {})

    clean_ds = (data_structure or "arrays").strip().lower()
    if clean_ds not in structures:
        raise EdgeCaseLabError(
            f"Unsupported data structure '{data_structure}'. "
            f"Valid options: {', '.join(structures.keys())}."
        )

    entry = structures[clean_ds]
    raw_vectors: List[Dict[str, Any]] = entry.get("test_vectors", [])

    filtered_vectors: List[Dict[str, Any]] = []
    for vec in raw_vectors:
        tags = set(vec.get("tags") or [])
        if not allow_negatives and "negatives" in tags:
            continue
        if not allow_duplicates and "duplicates" in tags:
            continue
        if not allow_empty and "empty" in tags:
            continue
        if not include_large_scale and "scale" in tags:
            continue
        filtered_vectors.append(vec)

    if not filtered_vectors:
        filtered_vectors = list(raw_vectors)

    copy_all_blob = "\n\n".join(
        f"# Case {idx}: {v['label']}\n{v['input_vector']}"
        for idx, v in enumerate(filtered_vectors, start=1)
    )

    suite = {
        "data_structure": clean_ds,
        "label": entry["label"],
        "available_structures": {k: v["label"] for k, v in structures.items()},
        "constraints_applied": {
            "allow_negatives": bool(allow_negatives),
            "allow_duplicates": bool(allow_duplicates),
            "allow_empty": bool(allow_empty),
            "include_large_scale": bool(include_large_scale),
        },
        "checklist_items": entry.get("checklist_items", []),
        "test_vectors": filtered_vectors,
        "vector_count": len(filtered_vectors),
        "copy_all_vectors_text": copy_all_blob,
    }
    suite["markdown_export"] = render_edge_case_suite_markdown(suite)
    return suite


def render_edge_case_suite_markdown(suite: Dict[str, Any]) -> str:
    lines: List[str] = [
        f"# OA Pre-Submit Boundary Checklist & Edge-Case Suite — {suite['label']}",
        "",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Test Vectors Included:** {suite['vector_count']}",
        "",
        "## Pre-Submit Boundary Checklist",
        "",
    ]

    for item in suite.get("checklist_items", []):
        lines.append(f"- [ ] **{item['rule']}** — {item['pitfall']}")

    lines.extend(["", "## Concrete Copy-Paste Test Vectors", ""])
    for idx, vec in enumerate(suite.get("test_vectors", []), start=1):
        lines.extend(
            [
                f"### {idx}. {vec['label']}",
                f"- **What It Catches:** {vec['why_it_breaks']}",
                "```text",
                vec["input_vector"],
                "```",
                "",
            ]
        )

    return "\n".join(lines)
