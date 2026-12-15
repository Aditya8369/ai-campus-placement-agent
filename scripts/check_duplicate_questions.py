#!/usr/bin/env python3
"""
Question Bank Duplicate & Near-Duplicate Detector (#1800)
=========================================================
Normalises question text across JSON question banks and reports exact and
near-duplicate entries using configurable sequence similarity.

Runs in warning mode by default (exit code 0) so CI highlights potential
repetitive questions on question-file changes without blocking merges.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DEFAULT_SIMILARITY_THRESHOLD = 0.85

DEFAULT_QUESTION_FILES = (
    "data/aptitude_questions.json",
    "data/aptitude_question_bank.json",
    "data/interview_questions.json",
    "data/output_prediction_questions.json",
    "data/skill_verification_quizzes.json",
    "data/sql_interview_challenges.json",
    "data/core_cs_flashcards.json",
)


def get_default_similarity_threshold(threshold: Optional[float] = None) -> float:
    """Resolve and validate similarity threshold from argument, config, or env."""
    if threshold is None:
        env_raw = os.getenv("QUESTION_SIMILARITY_THRESHOLD")
        if env_raw is not None and env_raw.strip() != "":
            val = float(env_raw)
        else:
            try:
                import config
                val = float(getattr(config, "QUESTION_SIMILARITY_THRESHOLD", DEFAULT_SIMILARITY_THRESHOLD))
            except Exception:
                val = DEFAULT_SIMILARITY_THRESHOLD
    else:
        val = float(threshold)

    if not (0.0 < val <= 1.0):
        raise ValueError("Similarity threshold must be strictly greater than 0.0 and at most 1.0.")
    return val


def normalize_question_text(text: str) -> str:
    """Lowercases text, strips punctuation, and collapses repeated whitespace."""
    cleaned = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_text_similarity(text_a: str, text_b: str) -> float:
    """Computes normalised text similarity ratio in [0.0, 1.0]."""
    norm_a = normalize_question_text(text_a)
    norm_b = normalize_question_text(text_b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0
    return round(difflib.SequenceMatcher(None, norm_a, norm_b).ratio(), 4)


def _extract_item_text(item: Dict[str, Any]) -> str:
    """Extracts comparable text from heterogeneous question bank schemas."""
    base = (
        item.get("question")
        or item.get("prompt")
        or item.get("problem_statement")
        or item.get("title")
        or ""
    )
    base_str = str(base).strip()
    snippet = str(item.get("code_snippet") or "").strip()
    if snippet:
        return f"{base_str}\n{snippet}".strip()
    return base_str


def _collect_question_dicts(payload: Any) -> List[Dict[str, Any]]:
    """Extracts question records from list- or dict-based question JSON files."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []

    for key in ("questions", "challenges", "cards", "scenarios"):
        val = payload.get(key)
        if isinstance(val, list):
            return [item for item in val if isinstance(item, dict)]

    skills = payload.get("skills")
    if skills is not None:
        collected: List[Dict[str, Any]] = []
        skill_items = skills if isinstance(skills, list) else list(skills.values()) if isinstance(skills, dict) else []
        for entry in skill_items:
            if isinstance(entry, dict) and isinstance(entry.get("questions"), list):
                collected.extend(q for q in entry["questions"] if isinstance(q, dict))
        return collected

    return []


def extract_questions_from_file(file_path: Path) -> List[Dict[str, Any]]:
    """Reads a question JSON file and returns normalized metadata records."""
    path = Path(file_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = _collect_question_dicts(raw)
    extracted: List[Dict[str, Any]] = []

    for idx, item in enumerate(items, start=1):
        text = _extract_item_text(item)
        norm = normalize_question_text(text)
        if not norm:
            continue
        qid = str(item.get("id") or f"item-{idx}")
        extracted.append(
            {
                "id": qid,
                "file": str(path),
                "index": idx,
                "text": text,
                "normalized": norm,
            }
        )
    return extracted


def find_duplicate_questions(
    questions: Sequence[Dict[str, Any]],
    threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Detects exact and near-duplicate question pairs above `threshold`."""
    resolved_threshold = get_default_similarity_threshold(threshold)
    prepared: List[Dict[str, Any]] = []
    for idx, q in enumerate(questions, start=1):
        raw_text = str(q.get("text") or _extract_item_text(q) or "").strip()
        norm = str(q.get("normalized") or normalize_question_text(raw_text)).strip()
        if not norm:
            continue
        prepared.append(
            {
                "id": str(q.get("id") or f"q-{idx}"),
                "file": str(q.get("file") or "<inline>"),
                "index": int(q.get("index") or idx),
                "text": raw_text,
                "normalized": norm,
            }
        )

    exact_duplicates: List[Dict[str, Any]] = []
    near_duplicates: List[Dict[str, Any]] = []

    for i in range(len(prepared)):
        qa = prepared[i]
        norm_a = qa["normalized"]
        len_a = len(norm_a)
        for j in range(i + 1, len(prepared)):
            qb = prepared[j]
            norm_b = qb["normalized"]
            len_b = len(norm_b)

            if norm_a == norm_b:
                exact_duplicates.append(
                    {
                        "match_type": "exact",
                        "similarity": 1.0,
                        "question_a": {"id": qa["id"], "file": qa["file"], "index": qa["index"], "text": qa["text"]},
                        "question_b": {"id": qb["id"], "file": qb["file"], "index": qb["index"], "text": qb["text"]},
                    }
                )
                continue

            # SequenceMatcher upper bound: 2 * min(len_a, len_b) / (len_a + len_b)
            max_possible = (2.0 * min(len_a, len_b)) / (len_a + len_b)
            if max_possible < resolved_threshold:
                continue

            score = round(difflib.SequenceMatcher(None, norm_a, norm_b).ratio(), 4)
            if score >= resolved_threshold:
                near_duplicates.append(
                    {
                        "match_type": "near",
                        "similarity": score,
                        "question_a": {"id": qa["id"], "file": qa["file"], "index": qa["index"], "text": qa["text"]},
                        "question_b": {"id": qb["id"], "file": qb["file"], "index": qb["index"], "text": qb["text"]},
                    }
                )

    findings = sorted(
        exact_duplicates + near_duplicates,
        key=lambda item: (-item["similarity"], item["question_a"]["file"], item["question_a"]["id"]),
    )

    return {
        "threshold": resolved_threshold,
        "total_questions": len(prepared),
        "exact_count": len(exact_duplicates),
        "near_count": len(near_duplicates),
        "total_findings": len(findings),
        "exact_duplicates": exact_duplicates,
        "near_duplicates": near_duplicates,
        "findings": findings,
    }


def scan_question_files(
    paths: Optional[Sequence[Path]] = None,
    threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Loads question datasets from `paths` (or defaults) and checks for duplicates."""
    target_paths: List[Path] = []
    if paths:
        for raw_p in paths:
            p = Path(raw_p)
            if p.is_dir():
                target_paths.extend(sorted(p.glob("*.json")))
            elif p.exists():
                target_paths.append(p)
    else:
        for rel in DEFAULT_QUESTION_FILES:
            candidate = ROOT_DIR / rel
            if candidate.exists():
                target_paths.append(candidate)

    all_questions: List[Dict[str, Any]] = []
    scanned_files: List[str] = []
    for p in target_paths:
        all_questions.extend(extract_questions_from_file(p))
        scanned_files.append(str(p))

    report = find_duplicate_questions(all_questions, threshold=threshold)
    report["scanned_files"] = scanned_files
    return report


def format_warning_report(report: Dict[str, Any], github_actions: bool = False) -> str:
    """Formats duplicate findings as human-readable warnings (plus GH Actions annotations)."""
    lines = [
        (
            f"Scanned {report['total_questions']} questions across "
            f"{len(report.get('scanned_files', []))} file(s) "
            f"(threshold={report['threshold']:.2f}): "
            f"{report['exact_count']} exact, {report['near_count']} near-duplicate(s)."
        )
    ]
    for finding in report["findings"]:
        qa = finding["question_a"]
        qb = finding["question_b"]
        pct = f"{finding['similarity'] * 100:.1f}%"
        msg = (
            f"[{finding['match_type'].upper()} {pct}] "
            f"{qa['file']}#{qa['id']} matches {qb['file']}#{qb['id']}"
        )
        if github_actions:
            lines.append(f"::warning file={qb['file']},title=Duplicate Question ({pct})::{msg}")
        else:
            lines.append(f"[WARNING] {msg}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check JSON question banks for exact and near-duplicate questions."
    )
    parser.add_argument(
        "--files",
        nargs="*",
        type=Path,
        default=None,
        help="Question JSON files or directories to scan (defaults to built-in question datasets).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Normalised similarity threshold in (0, 1] (default: 0.85 or QUESTION_SIMILARITY_THRESHOLD).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Emit machine-readable JSON output.",
    )
    parser.add_argument(
        "--fail-on-duplicates",
        action="store_true",
        default=False,
        help="Exit with code 1 when duplicates are detected (default: warn and exit 0).",
    )
    args = parser.parse_args(argv)

    try:
        report = scan_question_files(paths=args.files, threshold=args.threshold)
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"Error scanning question files: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        in_gha = os.getenv("GITHUB_ACTIONS", "").lower() == "true"
        output = format_warning_report(report, github_actions=in_gha)
        print(output)

        summary_path = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
        if in_gha and summary_path:
            summary_lines = [
                "### Question Bank Duplicate Warning Report",
                f"- **Questions scanned**: {report['total_questions']}",
                f"- **Threshold**: `{report['threshold']:.2f}`",
                f"- **Exact duplicates**: {report['exact_count']}",
                f"- **Near-duplicates**: {report['near_count']}",
            ]
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write("\n".join(summary_lines) + "\n")

    if args.fail_on_duplicates and report["total_findings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
