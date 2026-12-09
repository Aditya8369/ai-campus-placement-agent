"""
Deterministic Learning Roadmap Rescheduler (#1237).

Adjusts a multi-week study roadmap when a student falls behind (e.g. missed weeks
or reduced weekly hours due to exams) using deterministic prioritization rules
and zero AI/network calls:
- Never drops a high-priority skill gap.
- Drops or merges low-priority revision items and low-priority topics first.
- Preserves the original roadmap verbatim alongside the list of changes made.
"""

import copy
import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple


PRIORITY_RANK = {"high": 3, "medium": 2, "low": 1}

DEFAULT_SKILL_PRIORITIES: Dict[str, str] = {
    "python": "High",
    "java": "High",
    "c++": "High",
    "javascript": "High",
    "sql": "High",
    "data structures": "High",
    "algorithms": "High",
    "git": "High",
    "rest apis": "High",
    "linux": "High",
    "docker": "High",
    "system design": "High",
    "react": "Medium",
    "node.js": "Medium",
    "flask": "Medium",
    "fastapi": "Medium",
    "django": "Medium",
    "spring boot": "Medium",
    "postgresql": "Medium",
    "mongodb": "Medium",
    "redis": "Medium",
    "ci/cd": "Medium",
    "aws": "Medium",
    "kubernetes": "Low",
    "graphql": "Low",
    "kafka": "Low",
    "terraform": "Low",
    "tableau": "Low",
    "power bi": "Low",
    "tailwind css": "Low",
}


def _normalize_priority(raw: Any, fallback: str = "Medium") -> str:
    val = str(raw or "").strip().lower()
    if val in ("high", "critical", "essential", "p0", "p1"):
        return "High"
    if val in ("low", "optional", "nice-to-have", "p3"):
        return "Low"
    if val in ("medium", "moderate", "p2"):
        return "Medium"
    return fallback


def extract_skill_priorities(results: Optional[Mapping[str, Any]]) -> Tuple[List[str], Dict[str, str]]:
    """
    Inspect `analysis['results']` (skill_gap + missing_skills) to determine
    high-priority skill gaps and a skill -> priority mapping without AI calls.
    """
    if not isinstance(results, Mapping):
        return [], {}

    priorities: Dict[str, str] = {}
    high_skills: List[str] = []
    seen_high: Set[str] = set()

    skill_gaps = results.get("skill_gap")
    if isinstance(skill_gaps, list):
        for sg in skill_gaps:
            if isinstance(sg, Mapping):
                name = str(sg.get("skill") or sg.get("missing_skill") or "").strip()
                if not name:
                    continue
                prio = _normalize_priority(
                    sg.get("importance") or sg.get("priority"),
                    fallback=DEFAULT_SKILL_PRIORITIES.get(name.lower(), "Medium"),
                )
                priorities[name.lower()] = prio
                if prio == "High" and name.lower() not in seen_high:
                    high_skills.append(name)
                    seen_high.add(name.lower())
            elif isinstance(sg, str) and sg.strip():
                key = sg.strip().lower()
                prio = priorities.get(key) or DEFAULT_SKILL_PRIORITIES.get(key, "Medium")
                priorities[key] = prio
                if prio == "High" and key not in seen_high:
                    high_skills.append(sg.strip())
                    seen_high.add(key)

    job_match = results.get("job_match") or results.get("job_compatibility") or {}
    if isinstance(job_match, Mapping):
        missing = job_match.get("missing_skills") or []
        if isinstance(missing, str):
            missing = [m.strip() for m in missing.split(",") if m.strip()]
        if isinstance(missing, list):
            for idx, m in enumerate(missing):
                name = m.get("skill") if isinstance(m, Mapping) else str(m).strip()
                if not name:
                    continue
                key = name.lower()
                if key not in priorities:
                    fallback = "High" if idx < 2 else DEFAULT_SKILL_PRIORITIES.get(key, "Medium")
                    priorities[key] = fallback
                    if fallback == "High" and key not in seen_high:
                        high_skills.append(name)
                        seen_high.add(key)

    return high_skills, priorities


def _extract_week_number(week_obj: Mapping[str, Any], default_idx: int) -> int:
    if week_obj.get("week_number") is not None:
        try:
            return max(1, int(week_obj["week_number"]))
        except (TypeError, ValueError):
            pass
    raw_week = str(week_obj.get("week") or "").strip()
    digits = "".join(ch for ch in raw_week if ch.isdigit())
    if digits:
        try:
            return max(1, int(digits))
        except ValueError:
            pass
    return default_idx


def _skill_priority(
    skill_name: str,
    high_set: Set[str],
    priority_map: Dict[str, str],
    week_priority: Optional[str] = None,
) -> str:
    key = skill_name.strip().lower()
    if key in high_set:
        return "High"
    if key in priority_map:
        return priority_map[key]
    if key in DEFAULT_SKILL_PRIORITIES:
        return DEFAULT_SKILL_PRIORITIES[key]
    if week_priority in ("High", "Medium", "Low"):
        return week_priority
    return "Medium"


def _classify_week_priority(
    week_obj: Mapping[str, Any],
    high_set: Set[str],
    priority_map: Dict[str, str],
) -> str:
    explicit_week_prio = (
        _normalize_priority(week_obj.get("priority") or week_obj.get("importance"), fallback="")
        if (week_obj.get("priority") or week_obj.get("importance"))
        else ""
    )
    if explicit_week_prio == "High":
        return "High"

    skills = week_obj.get("skills") or []
    best_rank = PRIORITY_RANK.get(explicit_week_prio.lower(), 0)
    for sk in skills:
        prio = _skill_priority(str(sk), high_set, priority_map, explicit_week_prio or None)
        best_rank = max(best_rank, PRIORITY_RANK.get(prio.lower(), 2))

    # Also detect high-priority keywords mentioned in focus/topics when skills list is absent
    if not skills and high_set:
        haystack = " ".join(
            [str(week_obj.get("focus") or "")]
            + [str(t) for t in (week_obj.get("topics") or week_obj.get("tasks") or [])]
        ).lower()
        for hs in high_set:
            if hs and hs in haystack:
                best_rank = 3
                break

    if best_rank >= 3:
        return "High"
    if best_rank == 1:
        return "Low"
    return "Medium"


def _dedupe_preserve_order(items: Sequence[str]) -> List[str]:
    out: List[str] = []
    seen: Set[str] = set()
    for item in items:
        text = str(item or "").strip()
        if not text:
            continue
        norm = text.lower()
        if norm not in seen:
            seen.add(norm)
            out.append(text)
    return out


def reschedule_roadmap(
    original_plan: Sequence[Mapping[str, Any]],
    *,
    weeks_lost: int = 0,
    available_hours_per_week: Optional[float] = None,
    completed_week_numbers: Optional[Sequence[int]] = None,
    high_priority_skills: Optional[Sequence[str]] = None,
    skill_priorities: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Deterministically redistribute remaining roadmap topics across the remaining
    weeks and available weekly hours without any AI call.

    Guarantees:
    - Original roadmap (`original_plan`) is preserved untouched.
    - High-priority skill gaps are never dropped.
    - Low-priority revision tasks and low-priority items are dropped/merged first.
    - `available_hours_per_week == 0` pauses active weekly load cleanly while
      retaining every high-priority skill gap and listing all changes.
    """
    preserved_original: List[Dict[str, Any]] = [copy.deepcopy(dict(w)) for w in (original_plan or [])]
    if not preserved_original:
        return {
            "success": True,
            "generated_by": "deterministic_rescheduler",
            "original_plan": [],
            "plan": [],
            "rescheduled_plan": [],
            "changes": [],
            "preserved_high_priority_skills": [],
            "dropped_skills": [],
            "summary": {
                "original_weeks": 0,
                "remaining_weeks": 0,
                "weeks_lost": 0,
                "available_hours_per_week": int(available_hours_per_week or 0),
                "is_paused": False,
                "high_priority_preserved_count": 0,
                "dropped_revision_count": 0,
                "merged_weeks_count": 0,
            },
        }

    # Build priority map
    priority_map: Dict[str, str] = {
        str(k).strip().lower(): _normalize_priority(v)
        for k, v in (skill_priorities or {}).items()
        if str(k).strip()
    }
    high_skill_names: List[str] = []
    high_set: Set[str] = set()
    for hs in (high_priority_skills or []):
        clean = str(hs or "").strip()
        if clean and clean.lower() not in high_set:
            high_set.add(clean.lower())
            high_skill_names.append(clean)
            priority_map[clean.lower()] = "High"
    for k, v in priority_map.items():
        if v == "High" and k not in high_set:
            high_set.add(k)
            high_skill_names.append(k)

    # Filter uncompleted weeks while keeping original ordering intact
    completed_set = {int(n) for n in (completed_week_numbers or []) if str(n).isdigit()}
    remaining_sources: List[Dict[str, Any]] = []
    for idx, wk in enumerate(preserved_original, start=1):
        wk_num = _extract_week_number(wk, idx)
        if wk_num in completed_set:
            continue
        wk_copy = copy.deepcopy(wk)
        wk_copy["_orig_week_num"] = wk_num
        wk_copy["_orig_label"] = str(wk_copy.get("week") or f"Week {wk_num}")
        wk_copy["_prio"] = _classify_week_priority(wk_copy, high_set, priority_map)
        # Collect high-priority skills explicitly referenced in original weeks too
        if wk_copy["_prio"] == "High":
            for sk in (wk_copy.get("skills") or []):
                sk_clean = str(sk or "").strip()
                if sk_clean and sk_clean.lower() not in high_set:
                    sk_p = _skill_priority(sk_clean, high_set, priority_map, "High")
                    if sk_p == "High":
                        high_set.add(sk_clean.lower())
                        high_skill_names.append(sk_clean)
        remaining_sources.append(wk_copy)

    if not remaining_sources:
        remaining_sources = [copy.deepcopy(preserved_original[-1])]
        remaining_sources[0]["_orig_week_num"] = _extract_week_number(remaining_sources[0], len(preserved_original))
        remaining_sources[0]["_orig_label"] = str(remaining_sources[0].get("week") or f"Week {len(preserved_original)}")
        remaining_sources[0]["_prio"] = _classify_week_priority(remaining_sources[0], high_set, priority_map)

    try:
        safe_weeks_lost = max(0, int(weeks_lost or 0))
    except (TypeError, ValueError):
        safe_weeks_lost = 0

    orig_hours_list = [int(w.get("estimated_hours") or 10) for w in remaining_sources]
    orig_avg_hours = max(1, round(sum(orig_hours_list) / len(orig_hours_list)))
    if available_hours_per_week is None:
        target_hours = orig_avg_hours
    else:
        try:
            target_hours = max(0, int(round(float(available_hours_per_week))))
        except (TypeError, ValueError):
            target_hours = orig_avg_hours

    num_source = len(remaining_sources)
    remaining_weeks = max(1, num_source - safe_weeks_lost)
    changes: List[Dict[str, Any]] = []
    dropped_skills: List[str] = []
    dropped_revision_count = 0
    merged_weeks_count = 0

    # Zero-hours edge case: pause schedule without dropping high-priority skill gaps
    if target_hours == 0:
        all_high_skills: List[str] = []
        seen_hp: Set[str] = set()
        for src in remaining_sources:
            for sk in (src.get("skills") or []):
                sk_str = str(sk).strip()
                if _skill_priority(sk_str, high_set, priority_map, src["_prio"]) == "High":
                    if sk_str.lower() not in seen_hp:
                        seen_hp.add(sk_str.lower())
                        all_high_skills.append(sk_str)
            rev_tasks = src.get("revision_tasks") or []
            if rev_tasks:
                dropped_revision_count += len(rev_tasks)
                changes.append({
                    "type": "dropped_revision",
                    "from_week": src["_orig_label"],
                    "message": f"Removed {len(rev_tasks)} revision task(s) from {src['_orig_label']} while paused.",
                })
        for hs in high_skill_names:
            if hs.lower() not in seen_hp:
                seen_hp.add(hs.lower())
                all_high_skills.append(hs)

        paused_plan: List[Dict[str, Any]] = []
        for idx in range(remaining_weeks):
            week_num = idx + 1
            week_skills = all_high_skills if idx == 0 else []
            topics = (
                [f"Paused (0 hrs/week): retain focus on high-priority gap '{sk}' once study time resumes." for sk in week_skills]
                if week_skills
                else ["Study paused this week (0 hrs/week available). Resume with high-priority skill gaps first."]
            )
            paused_plan.append({
                "week": f"Week {week_num}",
                "week_number": week_num,
                "skills": week_skills,
                "topics": topics,
                "coding_practice": [],
                "mini_projects": [],
                "revision_tasks": [],
                "practice_task": "Pause week — 0 hrs scheduled. Keep high-priority goals bookmarked." if idx == 0 else "",
                "resource_types": [],
                "curated_resources": [],
                "has_curated_resources": False,
                "estimated_hours": 0,
                "is_paused": True,
                "priority": "High" if week_skills else "Low",
            })

        changes.insert(0, {
            "type": "paused",
            "message": (
                f"Schedule paused because 0 hrs/week were allocated. All {len(all_high_skills)} "
                "high-priority skill gap(s) remain preserved until study hours resume."
            ),
        })
        if safe_weeks_lost > 0:
            changes.append({
                "type": "compressed_timeline",
                "message": f"Compressed remaining timeline by {safe_weeks_lost} week(s) ({num_source} -> {remaining_weeks} weeks).",
            })

        return {
            "success": True,
            "generated_by": "deterministic_rescheduler",
            "original_plan": preserved_original,
            "plan": paused_plan,
            "rescheduled_plan": paused_plan,
            "changes": changes,
            "preserved_high_priority_skills": all_high_skills,
            "dropped_skills": dropped_skills,
            "summary": {
                "original_weeks": len(preserved_original),
                "remaining_weeks": remaining_weeks,
                "weeks_lost": safe_weeks_lost,
                "available_hours_per_week": 0,
                "is_paused": True,
                "high_priority_preserved_count": len(all_high_skills),
                "dropped_revision_count": dropped_revision_count,
                "merged_weeks_count": 0,
            },
        }

    # Positive hours: determine compression severity
    is_compressed = safe_weeks_lost > 0 or target_hours < orig_avg_hours

    # Filter / triage source weeks if we have more source weeks than target weeks
    # Partition weeks: never drop a week that holds a High-priority skill.
    high_weeks = [w for w in remaining_sources if w["_prio"] == "High"]
    medium_weeks = [w for w in remaining_sources if w["_prio"] == "Medium"]
    low_weeks = [w for w in remaining_sources if w["_prio"] == "Low"]

    kept_sources: List[Dict[str, Any]] = []
    # When compressed heavily, low-priority revision-only / low-priority skill weeks are candidates to drop/merge
    if safe_weeks_lost > 0 and len(low_weeks) > 0:
        max_droppable_low = max(0, num_source - remaining_weeks)
        dropped_low_candidates = low_weeks[-min(len(low_weeks), max_droppable_low):] if max_droppable_low > 0 else []
        dropped_low_ids = {id(w) for w in dropped_low_candidates}
        for dl in dropped_low_candidates:
            skills_desc = ", ".join(dl.get("skills") or [dl.get("focus") or dl["_orig_label"]])
            for sk in (dl.get("skills") or []):
                if _skill_priority(str(sk), high_set, priority_map, dl["_prio"]) != "High":
                    dropped_skills.append(str(sk))
            changes.append({
                "type": "dropped_low_priority",
                "from_week": dl["_orig_label"],
                "message": f"Dropped low-priority {dl['_orig_label']} items ({skills_desc}) to absorb lost weeks.",
            })
        kept_sources = [w for w in remaining_sources if id(w) not in dropped_low_ids]
    else:
        kept_sources = list(remaining_sources)

    # Preserve chronological order, ensuring `high_weeks` are all included
    kept_set_ids = {id(w) for w in kept_sources}
    for hw in high_weeks:
        if id(hw) not in kept_set_ids:
            kept_sources.append(hw)
            kept_set_ids.add(id(hw))

    # Build target buckets (`remaining_weeks` buckets)
    buckets: List[List[Dict[str, Any]]] = [[] for _ in range(remaining_weeks)]
    if len(kept_sources) <= remaining_weeks:
        for i, src in enumerate(kept_sources):
            buckets[i].append(src)
        # Fill any trailing empty slots cleanly only if `len(kept_sources) == remaining_weeks`
        buckets = [b for b in buckets if b]
        remaining_weeks = len(buckets)
    else:
        # Merge surplus `kept_sources` evenly across `remaining_weeks` buckets
        for i, src in enumerate(kept_sources):
            bucket_idx = min(remaining_weeks - 1, (i * remaining_weeks) // len(kept_sources))
            buckets[bucket_idx].append(src)

    # Trim topics proportionally to target weekly hours while keeping core high-priority items
    base_topics_cap = max(2, min(6, math.ceil(target_hours / 3)))
    rescheduled_plan: List[Dict[str, Any]] = []
    preserved_high_found: List[str] = []
    seen_high_found: Set[str] = set()

    for b_idx, group in enumerate(buckets, start=1):
        merged_skills: List[str] = []
        merged_topics: List[str] = []
        merged_coding: List[str] = []
        merged_projects: List[str] = []
        merged_questions: List[str] = []
        merged_revisions: List[str] = []
        merged_resources: List[Dict[str, Any]] = []
        merged_resource_types: List[str] = []
        practice_tasks: List[str] = []
        source_labels: List[str] = []

        # Order skills within merged week so High-priority skills come first
        ordered_group = sorted(
            group,
            key=lambda g: PRIORITY_RANK.get(g["_prio"].lower(), 2),
            reverse=True,
        )

        for src in group:
            source_labels.append(src["_orig_label"])

        for src in ordered_group:
            src_prio = src["_prio"]
            for sk in (src.get("skills") or []):
                sk_str = str(sk).strip()
                if not sk_str:
                    continue
                if sk_str not in merged_skills:
                    merged_skills.append(sk_str)
                if _skill_priority(sk_str, high_set, priority_map, src_prio) == "High":
                    if sk_str.lower() not in seen_high_found:
                        seen_high_found.add(sk_str.lower())
                        preserved_high_found.append(sk_str)

            src_topics = list(src.get("topics") or src.get("tasks") or [])
            if is_compressed and len(group) > 1:
                # Keep core topics for high/medium weeks; limit when merged
                cap = 2 if src_prio != "Low" else 1
                if len(src_topics) > cap:
                    dropped_count = len(src_topics) - cap
                    changes.append({
                        "type": "trimmed_topics",
                        "from_week": src["_orig_label"],
                        "to_week": f"Week {b_idx}",
                        "message": f"Compressed {src['_orig_label']}: kept top {cap} core topic(s), deferred {dropped_count} lower-weight topic(s).",
                    })
                src_topics = src_topics[:cap]
            merged_topics.extend(src_topics)

            merged_coding.extend(src.get("coding_practice") or [])
            if not is_compressed:
                merged_projects.extend(src.get("mini_projects") or [])
            merged_questions.extend(src.get("interview_questions") or [])

            pt = str(src.get("practice_task") or "").strip()
            if pt:
                practice_tasks.append(pt)
            merged_resource_types.extend(src.get("resource_types") or [])

            for cr in (src.get("curated_resources") or []):
                if isinstance(cr, Mapping) and not any(
                    existing.get("id") == cr.get("id") for existing in merged_resources
                ):
                    merged_resources.append(copy.deepcopy(dict(cr)))

            rev_list = list(src.get("revision_tasks") or [])
            if rev_list:
                if is_compressed:
                    dropped_revision_count += len(rev_list)
                    changes.append({
                        "type": "dropped_revision",
                        "from_week": src["_orig_label"],
                        "to_week": f"Week {b_idx}",
                        "message": f"Dropped {len(rev_list)} optional revision item(s) from {src['_orig_label']} to fit {target_hours} hrs/wk.",
                    })
                else:
                    merged_revisions.extend(rev_list)

        if len(group) > 1:
            merged_weeks_count += 1
            changes.append({
                "type": "merged_weeks",
                "from_weeks": source_labels,
                "to_week": f"Week {b_idx}",
                "message": f"Merged {', '.join(source_labels)} into Week {b_idx} ({target_hours} hrs/week).",
            })

        min_high_topics = sum(2 if s["_prio"] == "High" else 0 for s in ordered_group)
        week_topics_cap = max(base_topics_cap, min_high_topics)
        merged_topics = _dedupe_preserve_order(merged_topics)[:week_topics_cap]
        merged_coding = _dedupe_preserve_order(merged_coding)[:2]
        merged_projects = _dedupe_preserve_order(merged_projects)[:1]
        merged_questions = _dedupe_preserve_order(merged_questions)[:2]
        merged_resource_types = _dedupe_preserve_order(merged_resource_types)[:4]
        combined_practice = " | ".join(_dedupe_preserve_order(practice_tasks)[:2])

        week_prio = (
            "High"
            if any(_skill_priority(s, high_set, priority_map) == "High" for s in merged_skills)
            else ordered_group[0]["_prio"]
        )

        week_entry: Dict[str, Any] = {
            "week": f"Week {b_idx}",
            "week_number": b_idx,
            "skills": merged_skills,
            "topics": merged_topics,
            "coding_practice": merged_coding,
            "mini_projects": merged_projects,
            "interview_questions": merged_questions,
            "revision_tasks": merged_revisions,
            "practice_task": combined_practice,
            "resource_types": merged_resource_types,
            "curated_resources": merged_resources[:4],
            "has_curated_resources": len(merged_resources) > 0,
            "estimated_hours": target_hours,
            "priority": week_prio,
            "merged_from": source_labels,
            "is_paused": False,
        }
        # Preserve `focus` if original single-week format used it
        if len(group) == 1 and group[0].get("focus"):
            week_entry["focus"] = group[0]["focus"]
        elif merged_skills:
            week_entry["focus"] = f"Priority Focus: {', '.join(merged_skills)}"

        rescheduled_plan.append(week_entry)

    # Safety invariant: guarantee every high-priority skill gap is retained in the rescheduled plan
    missing_high_after = [
        hs for hs in high_skill_names if hs.lower() not in seen_high_found
    ]
    if missing_high_after and rescheduled_plan:
        for hs in missing_high_after:
            rescheduled_plan[0]["skills"].append(hs)
            rescheduled_plan[0]["topics"].insert(0, f"Core High-Priority Gap: {hs} fundamentals & practice")
            rescheduled_plan[0]["priority"] = "High"
            preserved_high_found.append(hs)
            seen_high_found.add(hs.lower())
        changes.append({
            "type": "protected_high_priority",
            "to_week": "Week 1",
            "message": f"Retained high-priority skill gap(s) {', '.join(missing_high_after)} in Week 1.",
        })

    if target_hours != orig_avg_hours:
        changes.append({
            "type": "adjusted_hours",
            "message": f"Adjusted weekly study budget from {orig_avg_hours} hrs/week to {target_hours} hrs/week.",
        })
    if safe_weeks_lost > 0:
        changes.insert(0, {
            "type": "compressed_timeline",
            "message": f"Redistributed remaining plan after losing {safe_weeks_lost} week(s): {num_source} weeks -> {len(rescheduled_plan)} weeks.",
        })

    return {
        "success": True,
        "generated_by": "deterministic_rescheduler",
        "original_plan": preserved_original,
        "plan": rescheduled_plan,
        "rescheduled_plan": rescheduled_plan,
        "changes": changes,
        "preserved_high_priority_skills": preserved_high_found,
        "dropped_skills": _dedupe_preserve_order(dropped_skills),
        "summary": {
            "original_weeks": len(preserved_original),
            "remaining_weeks": len(rescheduled_plan),
            "weeks_lost": safe_weeks_lost,
            "available_hours_per_week": target_hours,
            "is_paused": False,
            "high_priority_preserved_count": len(preserved_high_found),
            "dropped_revision_count": dropped_revision_count,
            "merged_weeks_count": merged_weeks_count,
        },
    }
