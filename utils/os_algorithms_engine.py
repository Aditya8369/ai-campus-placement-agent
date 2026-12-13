from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Tuple


class OsAlgorithmsError(Exception):
    """Raised when CPU scheduling or page-replacement inputs fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validate_processes(raw_processes: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_processes, list) or not raw_processes:
        raise OsAlgorithmsError("Provide at least one process with arrival_time and burst_time.")
    if len(raw_processes) > 15:
        raise OsAlgorithmsError("Maximum 15 processes are supported per simulation.")

    normalized: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, item in enumerate(raw_processes, start=1):
        if not isinstance(item, dict):
            raise OsAlgorithmsError(f"Process entry #{idx} must be a JSON object.")

        pid = str(item.get("pid") or f"P{idx}").strip()
        if not pid or len(pid) > 16:
            raise OsAlgorithmsError(f"Process #{idx} has an invalid PID.")
        if pid in seen_ids:
            raise OsAlgorithmsError(f"Duplicate process ID '{pid}' is not allowed.")
        seen_ids.add(pid)

        try:
            arrival = int(item.get("arrival_time", 0))
            burst = int(item.get("burst_time", 0))
        except (TypeError, ValueError) as exc:
            raise OsAlgorithmsError(
                f"Process '{pid}' arrival_time and burst_time must be integers."
            ) from exc

        if arrival < 0 or arrival > 500:
            raise OsAlgorithmsError(f"Process '{pid}' arrival_time must be between 0 and 500.")
        if burst < 1 or burst > 200:
            raise OsAlgorithmsError(f"Process '{pid}' burst_time must be between 1 and 200.")

        normalized.append(
            {
                "pid": pid,
                "arrival_time": arrival,
                "burst_time": burst,
                "order_index": idx,
            }
        )

    return normalized


def _merge_adjacent_gantt_blocks(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not blocks:
        return []
    merged: List[Dict[str, Any]] = [dict(blocks[0])]
    for blk in blocks[1:]:
        prev = merged[-1]
        if prev["pid"] == blk["pid"] and prev["end"] == blk["start"]:
            prev["end"] = blk["end"]
            prev["duration"] = prev["end"] - prev["start"]
        else:
            merged.append(dict(blk))
    return merged


def simulate_cpu_scheduling(
    algorithm: str,
    raw_processes: Sequence[Dict[str, Any]],
    time_quantum: int = 2,
) -> Dict[str, Any]:
    """
    Simulates FCFS, non-preemptive SJF, or Round Robin (RR) CPU scheduling and
    returns Gantt timeline slices alongside per-process and average waiting and
    turnaround times.
    """
    algo = (algorithm or "FCFS").strip().upper()
    if algo not in ("FCFS", "SJF", "RR"):
        raise OsAlgorithmsError(
            f"Unsupported scheduling algorithm '{algorithm}'. Choose FCFS, SJF, or RR."
        )

    processes = _validate_processes(list(raw_processes))

    try:
        quantum = int(time_quantum)
    except (TypeError, ValueError) as exc:
        raise OsAlgorithmsError("time_quantum must be an integer between 1 and 50.") from exc

    if algo == "RR" and not (1 <= quantum <= 50):
        raise OsAlgorithmsError("time_quantum for Round Robin must be between 1 and 50.")

    gantt: List[Dict[str, Any]] = []
    completion_by_pid: Dict[str, int] = {}

    if algo == "FCFS":
        ordered = sorted(processes, key=lambda p: (p["arrival_time"], p["order_index"]))
        current_time = 0
        for proc in ordered:
            if current_time < proc["arrival_time"]:
                gantt.append(
                    {
                        "pid": "IDLE",
                        "start": current_time,
                        "end": proc["arrival_time"],
                        "duration": proc["arrival_time"] - current_time,
                    }
                )
                current_time = proc["arrival_time"]

            start_t = current_time
            end_t = start_t + proc["burst_time"]
            gantt.append(
                {
                    "pid": proc["pid"],
                    "start": start_t,
                    "end": end_t,
                    "duration": proc["burst_time"],
                }
            )
            completion_by_pid[proc["pid"]] = end_t
            current_time = end_t

    elif algo == "SJF":
        remaining = [dict(p) for p in processes]
        current_time = 0
        while remaining:
            ready = [p for p in remaining if p["arrival_time"] <= current_time]
            if not ready:
                next_arrival = min(p["arrival_time"] for p in remaining)
                gantt.append(
                    {
                        "pid": "IDLE",
                        "start": current_time,
                        "end": next_arrival,
                        "duration": next_arrival - current_time,
                    }
                )
                current_time = next_arrival
                continue

            chosen = min(ready, key=lambda p: (p["burst_time"], p["arrival_time"], p["order_index"]))
            remaining.remove(chosen)

            start_t = current_time
            end_t = start_t + chosen["burst_time"]
            gantt.append(
                {
                    "pid": chosen["pid"],
                    "start": start_t,
                    "end": end_t,
                    "duration": chosen["burst_time"],
                }
            )
            completion_by_pid[chosen["pid"]] = end_t
            current_time = end_t

    else:  # Round Robin (RR)
        ordered = sorted(processes, key=lambda p: (p["arrival_time"], p["order_index"]))
        rem_burst: Dict[str, int] = {p["pid"]: p["burst_time"] for p in ordered}
        ready_queue: deque[Dict[str, Any]] = deque()
        idx = 0
        n = len(ordered)
        current_time = 0

        while idx < n and ordered[idx]["arrival_time"] <= current_time:
            ready_queue.append(ordered[idx])
            idx += 1

        while ready_queue or idx < n:
            if not ready_queue:
                next_arrival = ordered[idx]["arrival_time"]
                gantt.append(
                    {
                        "pid": "IDLE",
                        "start": current_time,
                        "end": next_arrival,
                        "duration": next_arrival - current_time,
                    }
                )
                current_time = next_arrival
                while idx < n and ordered[idx]["arrival_time"] <= current_time:
                    ready_queue.append(ordered[idx])
                    idx += 1
                continue

            proc = ready_queue.popleft()
            pid = proc["pid"]
            run_slice = min(quantum, rem_burst[pid])
            start_t = current_time
            end_t = start_t + run_slice

            gantt.append(
                {
                    "pid": pid,
                    "start": start_t,
                    "end": end_t,
                    "duration": run_slice,
                }
            )
            rem_burst[pid] -= run_slice
            current_time = end_t

            while idx < n and ordered[idx]["arrival_time"] <= current_time:
                ready_queue.append(ordered[idx])
                idx += 1

            if rem_burst[pid] > 0:
                ready_queue.append(proc)
            else:
                completion_by_pid[pid] = current_time

    merged_gantt = _merge_adjacent_gantt_blocks(gantt)
    total_span = max(1, merged_gantt[-1]["end"] - merged_gantt[0]["start"]) if merged_gantt else 1
    busy_time = sum(b["duration"] for b in merged_gantt if b["pid"] != "IDLE")

    for blk in merged_gantt:
        blk["width_pct"] = round((blk["duration"] / total_span) * 100.0, 2)

    process_rows: List[Dict[str, Any]] = []
    for proc in sorted(processes, key=lambda p: p["order_index"]):
        comp = completion_by_pid[proc["pid"]]
        tat = comp - proc["arrival_time"]
        wt = max(0, tat - proc["burst_time"])
        process_rows.append(
            {
                "pid": proc["pid"],
                "arrival_time": proc["arrival_time"],
                "burst_time": proc["burst_time"],
                "completion_time": comp,
                "turnaround_time": tat,
                "waiting_time": wt,
            }
        )

    count = len(process_rows)
    avg_tat = round(sum(r["turnaround_time"] for r in process_rows) / count, 2)
    avg_wt = round(sum(r["waiting_time"] for r in process_rows) / count, 2)
    cpu_util_pct = round((busy_time / total_span) * 100.0, 2)

    return {
        "algorithm": algo,
        "time_quantum": quantum if algo == "RR" else None,
        "total_duration": total_span,
        "cpu_utilization_pct": cpu_util_pct,
        "average_turnaround_time": avg_tat,
        "average_waiting_time": avg_wt,
        "gantt": merged_gantt,
        "processes": process_rows,
    }


def _parse_reference_string(raw_refs: Any) -> List[int]:
    if isinstance(raw_refs, list):
        tokens = [str(x).strip() for x in raw_refs if str(x).strip() != ""]
    else:
        raw_text = str(raw_refs or "").replace(",", " ")
        tokens = [tok.strip() for tok in raw_text.split() if tok.strip()]

    if not tokens:
        raise OsAlgorithmsError("Provide a non-empty page reference string (e.g., '7 0 1 2 0 3 0 4').")
    if len(tokens) > 60:
        raise OsAlgorithmsError("Page reference string cannot exceed 60 references.")

    pages: List[int] = []
    for tok in tokens:
        try:
            page_id = int(tok)
        except ValueError as exc:
            raise OsAlgorithmsError(f"Invalid page number '{tok}'; all page IDs must be integers.") from exc
        if not (0 <= page_id <= 99):
            raise OsAlgorithmsError(f"Page ID '{page_id}' must be between 0 and 99.")
        pages.append(page_id)

    return pages


def _simulate_single_page_policy(
    policy: str,
    pages: Sequence[int],
    frame_capacity: int,
) -> Dict[str, Any]:
    frames: List[int] = []
    fifo_order: deque[int] = deque()
    last_used_idx: Dict[int, int] = {}

    steps: List[Dict[str, Any]] = []
    page_faults = 0
    page_hits = 0

    for step_idx, page in enumerate(pages):
        evicted_page: Optional[int] = None

        if page in frames:
            status = "HIT"
            page_hits += 1
            last_used_idx[page] = step_idx
        else:
            status = "FAULT"
            page_faults += 1
            if len(frames) < frame_capacity:
                frames.append(page)
                fifo_order.append(page)
                last_used_idx[page] = step_idx
            else:
                if policy == "FIFO":
                    victim = fifo_order.popleft()
                elif policy == "LRU":
                    victim = min(frames, key=lambda p: last_used_idx.get(p, -1))
                else:  # OPTIMAL
                    def _next_use_distance(candidate: int) -> int:
                        for future_pos in range(step_idx + 1, len(pages)):
                            if pages[future_pos] == candidate:
                                return future_pos
                        return 10**9

                    victim = max(frames, key=_next_use_distance)

                evicted_page = victim
                victim_slot = frames.index(victim)
                frames[victim_slot] = page
                if policy == "FIFO":
                    fifo_order.append(page)
                last_used_idx.pop(victim, None)
                last_used_idx[page] = step_idx

        padded_frames: List[Optional[int]] = list(frames) + [None] * (frame_capacity - len(frames))
        steps.append(
            {
                "step": step_idx + 1,
                "page": page,
                "status": status,
                "evicted": evicted_page,
                "frames": padded_frames,
            }
        )

    total_refs = len(pages)
    hit_ratio_pct = round((page_hits / total_refs) * 100.0, 2)
    fault_ratio_pct = round((page_faults / total_refs) * 100.0, 2)

    return {
        "policy": policy,
        "frame_capacity": frame_capacity,
        "total_references": total_refs,
        "page_faults": page_faults,
        "page_hits": page_hits,
        "hit_ratio_pct": hit_ratio_pct,
        "fault_ratio_pct": fault_ratio_pct,
        "steps": steps,
    }


def simulate_page_replacement_suite(
    raw_references: Any,
    frame_count: int = 3,
    selected_policy: str = "ALL",
) -> Dict[str, Any]:
    """
    Computes page-fault counts, hit ratios, and step-by-step memory frame tables
    for FIFO, LRU, and Optimal page replacement policies.
    """
    pages = _parse_reference_string(raw_references)

    try:
        frames = int(frame_count)
    except (TypeError, ValueError) as exc:
        raise OsAlgorithmsError("frame_count must be an integer between 1 and 10.") from exc

    if not (1 <= frames <= 10):
        raise OsAlgorithmsError("frame_count must be between 1 and 10.")

    policy = (selected_policy or "ALL").strip().upper()
    if policy not in ("ALL", "FIFO", "LRU", "OPTIMAL"):
        raise OsAlgorithmsError(
            f"Unsupported policy '{selected_policy}'. Choose ALL, FIFO, LRU, or OPTIMAL."
        )

    policies_to_run = ("FIFO", "LRU", "OPTIMAL") if policy == "ALL" else (policy,)
    results = {
        pol: _simulate_single_page_policy(pol, pages=pages, frame_capacity=frames)
        for pol in policies_to_run
    }

    best_policy = min(results.values(), key=lambda r: r["page_faults"])["policy"]

    return {
        "reference_string": pages,
        "frame_count": frames,
        "best_policy": best_policy,
        "policies": results,
    }