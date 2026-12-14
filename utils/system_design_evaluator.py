import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class SystemDesignError(Exception):
    """Raised when system design prompt lookup or evaluation inputs are invalid."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def load_system_design_prompts(prompts_path: Optional[str] = None) -> List[Dict[str, Any]]:
    path = prompts_path or os.path.join("data", "system_design_prompts.json")
    if not os.path.exists(path):
        raise SystemDesignError(
            f"System design prompt catalog not found at '{path}'.",
            status_code=500,
        )
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("prompts", [])


def get_system_design_prompt(
    prompt_id: str,
    prompts_path: Optional[str] = None,
) -> Dict[str, Any]:
    clean_id = (prompt_id or "url_shortener").strip().lower()
    prompts = load_system_design_prompts(prompts_path)
    for item in prompts:
        if item["id"] == clean_id:
            return item
    raise SystemDesignError(
        f"Unknown system design prompt '{prompt_id}'. "
        f"Available prompts: {', '.join(p['id'] for p in prompts)}.",
        status_code=404,
    )


def evaluate_design_scratchpad(
    prompt_id: str,
    scratchpad_sections: Optional[Dict[str, Any]] = None,
    checked_rubric_ids: Optional[List[str]] = None,
    prompts_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Evaluates a student's System Design (LLD/HLD) scratchpad notes and self-check
    rubric selections against the prompt's architectural rubric:
      - Checks both explicit rubric checkboxes AND keyword signals in the student's
        written scratchpad sections (`api_contracts`, `data_model`, `architecture_scaling`,
        `tradeoffs_bottlenecks`).
      - Computes a 0–100% Architecture Completeness Score and highlights missing trade-offs.
    """
    prompt = get_system_design_prompt(prompt_id, prompts_path=prompts_path)
    sections = scratchpad_sections if isinstance(scratchpad_sections, dict) else {}

    api_notes = str(sections.get("api_contracts") or "").strip()
    data_notes = str(sections.get("data_model") or "").strip()
    arch_notes = str(sections.get("architecture_scaling") or "").strip()
    tradeoff_notes = str(sections.get("tradeoffs_bottlenecks") or "").strip()

    combined_notes = "\n\n".join(
        part for part in (api_notes, data_notes, arch_notes, tradeoff_notes) if part
    )
    lowered_notes = combined_notes.lower()
    word_count = len([w for w in combined_notes.split() if w])

    checked_set = {
        str(rid).strip() for rid in (checked_rubric_ids or []) if str(rid).strip()
    }

    if word_count == 0 and len(checked_set) == 0:
        raise SystemDesignError(
            "Please write design notes in the scratchpad or check at least one self-check rubric item."
        )

    rubric_results: List[Dict[str, Any]] = []
    covered_count = 0

    for item in prompt.get("rubric_items", []):
        rid = item["id"]
        keywords = [str(k).lower() for k in item.get("keywords", [])]
        matched_keywords = [
            kw
            for kw in keywords
            if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", lowered_notes)
        ]

        is_self_checked = rid in checked_set
        has_note_evidence = len(matched_keywords) >= 1
        is_covered = is_self_checked or has_note_evidence

        if is_covered:
            covered_count += 1

        rubric_results.append(
            {
                "id": rid,
                "label": item["label"],
                "guidance": item["guidance"],
                "is_self_checked": is_self_checked,
                "has_note_evidence": has_note_evidence,
                "is_covered": is_covered,
                "matched_keywords": matched_keywords,
            }
        )

    total_rubric = max(1, len(rubric_results))
    rubric_coverage_pct = (covered_count / total_rubric) * 80.0
    depth_bonus_pct = min(20.0, (word_count / 120.0) * 20.0)
    readiness_score = round(min(100.0, rubric_coverage_pct + depth_bonus_pct), 1)

    missing_items = [r for r in rubric_results if not r["is_covered"]]

    if readiness_score >= 85.0 and not missing_items:
        verdict = "Interview-Ready Blueprint — Covers Core Architecture & Trade-Offs"
    elif readiness_score >= 60.0:
        verdict = "Solid Draft — Address Highlighted Missing Rubric Areas Before Mock"
    else:
        verdict = "Early Sketch — Expand Data Model, Scaling & Failure Trade-Offs"

    return {
        "prompt_id": prompt["id"],
        "title": prompt["title"],
        "design_type": prompt["design_type"],
        "difficulty": prompt["difficulty"],
        "readiness_score_pct": readiness_score,
        "verdict": verdict,
        "word_count": word_count,
        "covered_rubric_count": covered_count,
        "total_rubric_count": len(rubric_results),
        "rubric_results": rubric_results,
        "missing_rubric_items": missing_items,
        "reference_notes": prompt.get("reference_notes", ""),
        "sections": {
            "api_contracts": api_notes,
            "data_model": data_notes,
            "architecture_scaling": arch_notes,
            "tradeoffs_bottlenecks": tradeoff_notes,
        },
    }


def export_design_blueprint_markdown(
    evaluation: Dict[str, Any],
    prompt: Dict[str, Any],
) -> str:
    """
    Renders the student's System Design scratchpad, self-check rubric scorecard,
    and reference solution highlights into GitHub Flavored Markdown (`.md`).
    """
    sec = evaluation["sections"]
    lines: List[str] = [
        f"# System Design ({evaluation['design_type']}) Blueprint — {evaluation['title']}",
        "",
        f"- **Architecture Completeness Score:** **{evaluation['readiness_score_pct']}%** ({evaluation['verdict']})",
        f"- **Rubric Coverage:** {evaluation['covered_rubric_count']} / {evaluation['total_rubric_count']} pillars",
        f"- **Generated At:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Problem Statement & Scale Constraints",
        "",
        prompt.get("problem_statement", ""),
        "",
    ]

    for constraint in prompt.get("scale_constraints", []):
        lines.append(f"- {constraint}")

    lines.extend(
        [
            "",
            "## Design Scratchpad Notes",
            "",
            "### 1. API Contracts & Core Interfaces",
            sec.get("api_contracts") or "_Not filled yet._",
            "",
            "### 2. Data Model, Schema & Storage Engine",
            sec.get("data_model") or "_Not filled yet._",
            "",
            "### 3. High-Level Architecture, Caching & Concurrency",
            sec.get("architecture_scaling") or "_Not filled yet._",
            "",
            "### 4. Bottlenecks, Failure Modes & Trade-Offs",
            sec.get("tradeoffs_bottlenecks") or "_Not filled yet._",
            "",
            "## Self-Check Architecture Rubric",
            "",
        ]
    )

    for r in evaluation["rubric_results"]:
        box = "[x]" if r["is_covered"] else "[ ]"
        lines.append(f"- {box} **{r['label']}**")
        lines.append(f"  - *Rubric Guidance:* {r['guidance']}")

    if evaluation.get("reference_notes"):
        lines.extend(
            [
                "",
                "## Reference Architecture Summary",
                "",
                evaluation["reference_notes"],
            ]
        )

    lines.append("")
    return "\n".join(lines)
