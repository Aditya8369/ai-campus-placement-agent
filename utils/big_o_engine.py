import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

ALGORITHM_CATEGORIES: Tuple[str, ...] = (
    "Sorting",
    "Graph",
    "Tree",
    "Dynamic Programming",
)

ALGORITHM_CATALOG: Tuple[Dict[str, Any], ...] = (
    {
        "id": "merge_sort",
        "name": "Merge Sort",
        "category": "Sorting",
        "best_time": "O(n log n)",
        "avg_time": "O(n log n)",
        "worst_time": "O(n log n)",
        "space": "O(n)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Guaranteed O(n log n) worst-case time and stability; ideal for linked lists and external sorting.",
        "quiz_prompt": "You need a comparison-based sort that guarantees O(n log n) worst-case time and preserves equal-element order on linked lists.",
    },
    {
        "id": "quick_sort",
        "name": "Quick Sort (Lomuto / Hoare)",
        "category": "Sorting",
        "best_time": "O(n log n)",
        "avg_time": "O(n log n)",
        "worst_time": "O(n^2)",
        "space": "O(log n)",
        "in_place": True,
        "stable": False,
        "interview_cue": "Cache-friendly O(n log n) average in-place sort; randomized pivot prevents O(n^2) on sorted input.",
        "quiz_prompt": "What is the worst-case time complexity of deterministic Quick Sort when the pivot consistently picks the smallest or largest element?",
    },
    {
        "id": "heap_sort",
        "name": "Heap Sort",
        "category": "Sorting",
        "best_time": "O(n log n)",
        "avg_time": "O(n log n)",
        "worst_time": "O(n log n)",
        "space": "O(1)",
        "in_place": True,
        "stable": False,
        "interview_cue": "Combines O(n log n) worst-case guarantee with O(1) auxiliary space via an in-place binary max-heap.",
        "quiz_prompt": "Which sorting algorithm guarantees O(n log n) worst-case time while requiring only O(1) auxiliary memory?",
    },
    {
        "id": "counting_sort",
        "name": "Counting Sort",
        "category": "Sorting",
        "best_time": "O(n + k)",
        "avg_time": "O(n + k)",
        "worst_time": "O(n + k)",
        "space": "O(n + k)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Non-comparison integer sort running in linear O(n + k) time when key range k is O(n).",
        "quiz_prompt": "What is the time complexity of Counting Sort on n integers bounded within range [0, k]?",
    },
    {
        "id": "bfs_graph",
        "name": "Breadth-First Search (BFS)",
        "category": "Graph",
        "best_time": "O(V + E)",
        "avg_time": "O(V + E)",
        "worst_time": "O(V + E)",
        "space": "O(V)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Finds shortest path in unweighted graphs in O(V + E) time using a FIFO queue.",
        "quiz_prompt": "What is the time complexity of Breadth-First Search on a graph represented with adjacency lists having V vertices and E edges?",
    },
    {
        "id": "dijkstra_heap",
        "name": "Dijkstra's Algorithm (Binary Min-Heap)",
        "category": "Graph",
        "best_time": "O((V + E) log V)",
        "avg_time": "O((V + E) log V)",
        "worst_time": "O((V + E) log V)",
        "space": "O(V + E)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Single-source shortest paths for non-negative edge weights; fails if negative-weight edges exist.",
        "quiz_prompt": "What is the worst-case time complexity of Dijkstra's shortest-path algorithm using an adjacency list and a binary min-heap?",
    },
    {
        "id": "bellman_ford",
        "name": "Bellman-Ford Algorithm",
        "category": "Graph",
        "best_time": "O(V * E)",
        "avg_time": "O(V * E)",
        "worst_time": "O(V * E)",
        "space": "O(V)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Handles negative edge weights and detects negative-weight cycles in V - 1 edge relaxation passes.",
        "quiz_prompt": "What is the worst-case time complexity of Bellman-Ford for single-source shortest paths on a graph with negative edge weights?",
    },
    {
        "id": "kruskal_mst",
        "name": "Kruskal's MST (with Path-Compressed DSU)",
        "category": "Graph",
        "best_time": "O(E log E)",
        "avg_time": "O(E log E)",
        "worst_time": "O(E log E)",
        "space": "O(V + E)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Sorts edges in O(E log E) and unites components in near-constant O(alpha(V)) amortized DSU operations.",
        "quiz_prompt": "What dominates the time complexity of Kruskal's Minimum Spanning Tree algorithm on a connected graph with E edges?",
    },
    {
        "id": "bst_search",
        "name": "Binary Search Tree (BST) Search / Insert",
        "category": "Tree",
        "best_time": "O(log n)",
        "avg_time": "O(log n)",
        "worst_time": "O(n)",
        "space": "O(h)",
        "in_place": True,
        "stable": True,
        "interview_cue": "Degrades to O(n) on skewed trees; self-balancing AVL or Red-Black trees enforce O(log n) height.",
        "quiz_prompt": "What is the worst-case search time in an unbalanced Binary Search Tree with n nodes?",
    },
    {
        "id": "avl_operations",
        "name": "AVL / Red-Black Tree Search, Insert & Delete",
        "category": "Tree",
        "best_time": "O(log n)",
        "avg_time": "O(log n)",
        "worst_time": "O(log n)",
        "space": "O(n)",
        "in_place": True,
        "stable": True,
        "interview_cue": "Strict height invariants guarantee O(log n) worst-case lookup, insertion, and deletion.",
        "quiz_prompt": "What is the worst-case insertion and deletion time complexity of a self-balancing Red-Black or AVL tree?",
    },
    {
        "id": "tree_lca_binary_lifting",
        "name": "Lowest Common Ancestor (Binary Lifting)",
        "category": "Tree",
        "best_time": "O(log n)",
        "avg_time": "O(log n)",
        "worst_time": "O(log n)",
        "space": "O(n log n)",
        "in_place": False,
        "stable": True,
        "interview_cue": "After O(n log n) preprocessing, answers arbitrary LCA(u, v) queries in O(log n) jumps.",
        "quiz_prompt": "With Binary Lifting preprocessed on an n-node tree, what is the query time complexity to find LCA(u, v)?",
    },
    {
        "id": "segment_tree_query",
        "name": "Segment Tree Range Query / Point Update",
        "category": "Tree",
        "best_time": "O(log n)",
        "avg_time": "O(log n)",
        "worst_time": "O(log n)",
        "space": "O(n)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Uses 4n array storage to answer range sum/min/max queries and point updates in O(log n).",
        "quiz_prompt": "What is the worst-case time complexity of a range sum query on a Segment Tree over an array of size n?",
    },
    {
        "id": "knapsack_01",
        "name": "0/1 Knapsack (Tabulation)",
        "category": "Dynamic Programming",
        "best_time": "O(n * W)",
        "avg_time": "O(n * W)",
        "worst_time": "O(n * W)",
        "space": "O(W)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Pseudo-polynomial O(n * W) time; space compresses from O(n * W) to O(W) by iterating capacity W backwards.",
        "quiz_prompt": "What is the time complexity of bottom-up 0/1 Knapsack with n items and integer capacity W?",
    },
    {
        "id": "lcs_2d",
        "name": "Longest Common Subsequence (LCS)",
        "category": "Dynamic Programming",
        "best_time": "O(m * n)",
        "avg_time": "O(m * n)",
        "worst_time": "O(m * n)",
        "space": "O(min(m, n))",
        "in_place": False,
        "stable": True,
        "interview_cue": "Compares prefixes of lengths m and n; rolling 1D row reduces auxiliary space to O(min(m, n)).",
        "quiz_prompt": "What is the standard DP time complexity to compute the Longest Common Subsequence of strings of lengths m and n?",
    },
    {
        "id": "lis_binary_search",
        "name": "Longest Increasing Subsequence (Patience / Binary Search)",
        "category": "Dynamic Programming",
        "best_time": "O(n log n)",
        "avg_time": "O(n log n)",
        "worst_time": "O(n log n)",
        "space": "O(n)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Maintains smallest tail element for each subsequence length and updates via bisect_left in O(n log n).",
        "quiz_prompt": "What is the optimal time complexity to compute the length of the Longest Increasing Subsequence using binary search?",
    },
    {
        "id": "matrix_chain_mult",
        "name": "Matrix Chain Multiplication (Interval DP)",
        "category": "Dynamic Programming",
        "best_time": "O(n^3)",
        "avg_time": "O(n^3)",
        "worst_time": "O(n^3)",
        "space": "O(n^2)",
        "in_place": False,
        "stable": True,
        "interview_cue": "Classic interval DP over O(n^2) sub-ranges [i..j] trying O(n) split points k per range.",
        "quiz_prompt": "What is the time complexity of standard interval DP for Matrix Chain Multiplication across n matrices?",
    },
)

CATALOG_BY_ID: Dict[str, Dict[str, Any]] = {item["id"]: item for item in ALGORITHM_CATALOG}

ALL_COMPLEXITY_DISTRACTORS: Tuple[str, ...] = (
    "O(1)",
    "O(log n)",
    "O(n)",
    "O(n + k)",
    "O(n log n)",
    "O(n^2)",
    "O(n^3)",
    "O(V + E)",
    "O((V + E) log V)",
    "O(V * E)",
    "O(E log E)",
    "O(n * W)",
    "O(m * n)",
)


class BigOEngineError(Exception):
    """Raised when Big-O catalog or quiz parameters fail validation."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def filter_algorithm_catalog(
    category: str = "ALL",
    query: str = "",
) -> List[Dict[str, Any]]:
    """
    Filters the algorithm complexity catalog by category (`Sorting`, `Graph`,
    `Tree`, `Dynamic Programming`, or `ALL`) and case-insensitive substring search.
    """
    clean_cat = (category or "ALL").strip()
    if clean_cat.upper() == "ALL":
        clean_cat = "ALL"
    elif clean_cat not in ALGORITHM_CATEGORIES:
        raise BigOEngineError(
            f"Unsupported category '{category}'. Allowed: ALL, {', '.join(ALGORITHM_CATEGORIES)}."
        )

    clean_q = (query or "").strip().lower()
    results: List[Dict[str, Any]] = []

    for item in ALGORITHM_CATALOG:
        if clean_cat != "ALL" and item["category"] != clean_cat:
            continue
        if clean_q:
            haystack = (
                f"{item['name']} {item['category']} {item['best_time']} "
                f"{item['avg_time']} {item['worst_time']} {item['space']} {item['interview_cue']}"
            ).lower()
            if clean_q not in haystack:
                continue
        results.append(dict(item))

    return results


def generate_big_o_quiz(
    category: str = "ALL",
    count: int = 5,
    seed: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """
    Generates a deterministic multiple-choice complexity quiz with 4 distinct
    Big-O options per question, hiding the answer key from client payloads.
    """
    try:
        q_count = int(count)
    except (TypeError, ValueError) as exc:
        raise BigOEngineError("count must be an integer between 1 and 12.") from exc

    if not (1 <= q_count <= 12):
        raise BigOEngineError("count must be between 1 and 12.")

    pool = filter_algorithm_catalog(category=category, query="")
    if not pool:
        raise BigOEngineError("No algorithms matched the requested category filter.", status_code=404)

    rng = random.Random(seed)
    selected = rng.sample(pool, k=min(q_count, len(pool)))

    questions: List[Dict[str, Any]] = []
    for idx, algo in enumerate(selected, start=1):
        correct_ans = algo["worst_time"]
        distractor_pool = [d for d in ALL_COMPLEXITY_DISTRACTORS if d != correct_ans]
        distractors = rng.sample(distractor_pool, k=3)
        options = [correct_ans, *distractors]
        rng.shuffle(options)

        questions.append(
            {
                "question_no": idx,
                "algorithm_id": algo["id"],
                "algorithm_name": algo["name"],
                "category": algo["category"],
                "prompt": algo["quiz_prompt"],
                "options": options,
            }
        )

    return questions


def grade_big_o_quiz(answers: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Grades submitted `{algorithm_id, selected_option}` pairs against `CATALOG_BY_ID`
    and returns accuracy metrics plus per-question explanations.
    """
    if not isinstance(answers, list) or not answers:
        raise BigOEngineError("Submit at least one quiz answer to grade.")
    if len(answers) > 20:
        raise BigOEngineError("Cannot grade more than 20 answers in a single submission.")

    breakdown: List[Dict[str, Any]] = []
    correct_count = 0

    for idx, entry in enumerate(answers, start=1):
        if not isinstance(entry, dict):
            raise BigOEngineError(f"Answer entry #{idx} must be a JSON object.")

        algo_id = str(entry.get("algorithm_id") or "").strip()
        selected = str(entry.get("selected_option") or "").strip()
        algo = CATALOG_BY_ID.get(algo_id)
        if algo is None:
            raise BigOEngineError(f"Unknown algorithm_id '{algo_id}'.", status_code=404)

        expected = algo["worst_time"]
        is_correct = selected == expected
        if is_correct:
            correct_count += 1

        breakdown.append(
            {
                "question_no": idx,
                "algorithm_id": algo_id,
                "algorithm_name": algo["name"],
                "category": algo["category"],
                "selected_option": selected or "(Unanswered)",
                "correct_option": expected,
                "is_correct": is_correct,
                "space_complexity": algo["space"],
                "explanation": algo["interview_cue"],
            }
        )

    total = len(breakdown)
    accuracy_pct = round((correct_count / total) * 100.0, 1)

    return {
        "total_questions": total,
        "correct_count": correct_count,
        "accuracy_pct": accuracy_pct,
        "results": breakdown,
    }