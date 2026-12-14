import json
import os
from typing import Any, Dict, List, Optional

VALID_STANCES: Dict[str, str] = {
    "balanced": "Balanced / Moderator Synthesis",
    "for": "For / In Favor of the Motion",
    "against": "Against / Counter-Perspective",
}

WORDS_PER_MINUTE_GD_SPEAKING = 145
TARGET_PITCH_SECONDS = 120


class GDPrepError(Exception):
    """Raised when GD topic lookup or argument brief inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_gd_topics_catalog(catalog_path: Optional[str] = None) -> Dict[str, Any]:
    path = catalog_path or os.path.join("data", "gd_topics_catalog.json")
    if not os.path.exists(path):
        raise GDPrepError(
            f"GD topics catalog not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def filter_gd_topics(
    category: str = "all",
    search_query: str = "",
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    catalog = load_gd_topics_catalog(catalog_path)
    categories: Dict[str, str] = catalog.get("categories", {})
    all_topics: List[Dict[str, Any]] = catalog.get("topics", [])

    clean_cat = (category or "all").strip().lower()
    if clean_cat != "all" and clean_cat not in categories:
        raise GDPrepError(
            f"Unsupported GD category '{category}'. "
            f"Valid options: all, {', '.join(categories.keys())}."
        )

    q = (search_query or "").strip().lower()
    matched: List[Dict[str, Any]] = []

    for topic in all_topics:
        if clean_cat != "all" and topic.get("category") != clean_cat:
            continue
        if q:
            haystack = " ".join(
                [
                    topic.get("title") or "",
                    topic.get("context_summary") or "",
                    " ".join(topic.get("for_points") or []),
                    " ".join(topic.get("against_points") or []),
                ]
            ).lower()
            if q not in haystack:
                continue
        item = dict(topic)
        item["category_label"] = categories.get(topic["category"], topic["category"])
        matched.append(item)

    return {
        "category": clean_cat,
        "query": search_query,
        "categories": categories,
        "stances": VALID_STANCES,
        "rebuttal_phrases": catalog.get("rebuttal_phrases", []),
        "total_topics": len(all_topics),
        "matched_count": len(matched),
        "topics": matched,
    }


def build_structured_gd_brief(
    topic_id: str,
    stance: str = "balanced",
    custom_notes: str = "",
    catalog_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Synthesizes a 2-minute Group Discussion pitch brief tailored to the
    student's chosen stance (`for`, `against`, or `balanced`), including:
      - Structured Opening Hook (first 20 seconds)
      - Data-Backed Talking Points & Statistics (next 75 seconds)
      - Diplomatic Rebuttal Phrases
      - Closing Synthesis Framework (final 25 seconds)
      - Estimated spoken duration & GitHub Flavored Markdown export
    """
    catalog = load_gd_topics_catalog(catalog_path)
    categories: Dict[str, str] = catalog.get("categories", {})
    topics_by_id: Dict[str, Dict[str, Any]] = {
        t["id"]: t for t in catalog.get("topics", [])
    }

    clean_tid = (topic_id or "ai_entry_level_jobs").strip().lower()
    topic = topics_by_id.get(clean_tid)
    if not topic:
        raise GDPrepError(
            f"Unknown GD topic ID '{topic_id}'. Valid options: {', '.join(topics_by_id.keys())}.",
            status_code=404,
        )

    clean_stance = (stance or "balanced").strip().lower()
    if clean_stance not in VALID_STANCES:
        raise GDPrepError(
            f"Unsupported stance '{stance}'. Valid options: {', '.join(VALID_STANCES.keys())}."
        )

    opening_hooks: Dict[str, str] = topic.get("opening_hooks", {})
    selected_hook = opening_hooks.get(clean_stance) or opening_hooks.get("balanced", "")

    for_pts: List[str] = topic.get("for_points", [])
    against_pts: List[str] = topic.get("against_points", [])
    stats: List[str] = topic.get("data_statistics", [])
    rebuttals: List[str] = catalog.get("rebuttal_phrases", [])
    closing = topic.get("closing_synthesis", "")

    if clean_stance == "for":
        primary_points = for_pts
        counter_points = against_pts[:2]
    elif clean_stance == "against":
        primary_points = against_pts
        counter_points = for_pts[:2]
    else:
        primary_points = [
            f"[In Favor] {for_pts[0]}" if for_pts else "",
            f"[Counter-View] {against_pts[0]}" if against_pts else "",
            f"[Synthesis] {for_pts[1]}" if len(for_pts) > 1 else "",
        ]
        primary_points = [p for p in primary_points if p]
        counter_points = [against_pts[1]] if len(against_pts) > 1 else []

    clean_notes = str(custom_notes or "").strip()[:1500]

    spoken_parts = [selected_hook] + primary_points + stats[:1] + [closing]
    if clean_notes:
        spoken_parts.append(clean_notes)
    spoken_text = " ".join(p for p in spoken_parts if p)
    word_count = len([w for w in spoken_text.split() if w])
    estimated_seconds = max(30, round((word_count / WORDS_PER_MINUTE_GD_SPEAKING) * 60))

    brief = {
        "topic_id": topic["id"],
        "title": topic["title"],
        "category": topic["category"],
        "category_label": categories.get(topic["category"], topic["category"]),
        "difficulty": topic.get("difficulty", "Medium"),
        "context_summary": topic.get("context_summary", ""),
        "stance": clean_stance,
        "stance_label": VALID_STANCES[clean_stance],
        "opening_hook": selected_hook,
        "talking_points": primary_points,
        "counter_points_to_anticipate": counter_points,
        "data_statistics": stats,
        "rebuttal_phrases": rebuttals,
        "closing_synthesis": closing,
        "custom_notes": clean_notes,
        "telemetry": {
            "word_count": word_count,
            "estimated_speaking_seconds": estimated_seconds,
            "target_seconds": TARGET_PITCH_SECONDS,
            "fits_two_minute_window": estimated_seconds <= TARGET_PITCH_SECONDS + 15,
        },
    }
    brief["markdown_export"] = render_gd_brief_markdown(brief)
    return brief


def render_gd_brief_markdown(brief: Dict[str, Any]) -> str:
    tel = brief["telemetry"]
    lines: List[str] = [
        f"# Group Discussion (GD) 2-Minute Prep Brief — {brief['title']}",
        "",
        f"- **Category:** {brief['category_label']} ({brief['difficulty']})",
        f"- **Selected Stance:** {brief['stance_label']}",
        f"- **Estimated Pitch Duration:** ~{tel['estimated_speaking_seconds']}s ({tel['word_count']} words | Target: 120s)",
        "",
        "## Context Summary",
        brief["context_summary"],
        "",
        "## 1. Opening Hook (0:00 – 0:20)",
        f"> {brief['opening_hook']}",
        "",
        "## 2. Core Talking Points (0:20 – 1:15)",
    ]
    for pt in brief["talking_points"]:
        lines.append(f"- {pt}")

    lines.extend(["", "## 3. Supporting Data & Statistics"])
    for st in brief["data_statistics"]:
        lines.append(f"- {st}")

    lines.extend(["", "## 4. Diplomatic Rebuttal Phrases"])
    for rb in brief["rebuttal_phrases"]:
        lines.append(f"- *\"{rb}\"*")

    lines.extend(
        [
            "",
            "## 5. Closing Synthesis (1:35 – 2:00)",
            f"> {brief['closing_synthesis']}",
        ]
    )

    if brief.get("custom_notes"):
        lines.extend(["", "## Personal Notes & Examples", brief["custom_notes"]])

    lines.append("")
    return "\n".join(lines)
