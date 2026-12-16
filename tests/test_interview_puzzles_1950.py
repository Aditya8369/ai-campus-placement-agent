"""
Tests for Interview Logical Puzzles (#1950):
- At least 25 curated puzzles with difficulty levels, progressive hints, and worked solutions
- Worked solution stays hidden until explicitly revealed by the student
- Solved status persists per student (and isolates accounts)
- Template, JS, blueprint, and route wiring checks
"""

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class TestInterviewPuzzlesDatasetAndLogic(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "puzzles_test.db")
        self.conn = sqlite3.connect(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_at_least_25_puzzles_with_difficulties_hints_and_solutions(self) -> None:
        from utils.interview_puzzles import DATA_FILE_PATH, load_interview_puzzles

        self.assertTrue(DATA_FILE_PATH.exists())
        catalog = load_interview_puzzles()
        puzzles = catalog["puzzles"]
        self.assertGreaterEqual(len(puzzles), 25)

        seen_ids = set()
        difficulties = set()
        for p in puzzles:
            self.assertNotIn(p["id"], seen_ids)
            seen_ids.add(p["id"])
            difficulties.add(p["difficulty"])
            self.assertGreaterEqual(len(p["hints"]), 2)
            self.assertTrue(p["solution"]["short_answer"])
            self.assertTrue(p["solution"]["explanation"])

        self.assertEqual(difficulties, {"Easy", "Medium", "Hard"})

    def test_solutions_hidden_until_revealed_and_progressive_hints(self) -> None:
        from utils.interview_puzzles import (
            get_progressive_hint,
            get_puzzles_for_student,
            reveal_puzzle_solution,
        )

        overview = get_puzzles_for_student(difficulty="Hard", student_id="stu_p1", conn=self.conn)
        self.assertGreaterEqual(len(overview["puzzles"]), 5)
        for p in overview["puzzles"]:
            self.assertEqual(p["difficulty"], "Hard")
            self.assertTrue(p["solution_hidden"])
            self.assertIsNone(p["solution"])

        pid = "two-eggs-100-floors"
        hint1 = get_progressive_hint(pid, hint_index=0, student_id="stu_p1", conn=self.conn)
        self.assertEqual(hint1["hints_revealed"], 1)
        self.assertTrue(hint1["has_more_hints"])
        self.assertTrue(hint1["solution_hidden"])
        self.assertIsNone(hint1["solution"])

        hint2 = get_progressive_hint(pid, hint_index=1, student_id="stu_p1", conn=self.conn)
        self.assertEqual(hint2["hints_revealed"], 2)
        self.assertIsNone(hint2["solution"])

        # Attempt recorded without reveal keeps solution hidden
        unrevealed = reveal_puzzle_solution(
            pid,
            attempt_text="Maybe 14 drops?",
            reveal=False,
            student_id="stu_p1",
            conn=self.conn,
        )
        self.assertTrue(unrevealed["attempted"])
        self.assertTrue(unrevealed["solution_hidden"])
        self.assertIsNone(unrevealed["solution"])

        # Explicit reveal exposes worked solution
        revealed = reveal_puzzle_solution(
            pid,
            attempt_text="14 drops using decreasing steps",
            reveal=True,
            student_id="stu_p1",
            conn=self.conn,
        )
        self.assertFalse(revealed["solution_hidden"])
        self.assertIn("14", revealed["solution"]["short_answer"])
        self.assertTrue(revealed["solution"]["explanation"])

    def test_solved_status_persists_per_student_and_session(self) -> None:
        from utils.interview_puzzles import (
            InterviewPuzzlesError,
            get_puzzles_for_student,
            set_puzzle_solved_status,
        )

        # Student A solves 2 puzzles
        r1 = set_puzzle_solved_status("three-bulbs-three-switches", solved=True, student_id="stu_a", conn=self.conn)
        r2 = set_puzzle_solved_status("bridge-and-torch-night", solved=True, student_id="stu_a", conn=self.conn)
        self.assertTrue(r1["persisted_to_db"])
        self.assertEqual(r2["summary"]["solved_count"], 2)

        # Fresh connection verifies SQLite persistence and account isolation
        fresh_conn = sqlite3.connect(self.db_path)
        try:
            state_a = get_puzzles_for_student(student_id="stu_a", conn=fresh_conn)
            solved_ids_a = {p["id"] for p in state_a["puzzles"] if p["solved"]}
            self.assertEqual(solved_ids_a, {"three-bulbs-three-switches", "bridge-and-torch-night"})

            state_b = get_puzzles_for_student(student_id="stu_b", conn=fresh_conn)
            self.assertEqual(state_b["summary"]["solved_count"], 0)
        finally:
            fresh_conn.close()

        # Unmarking solved decrements counter
        r3 = set_puzzle_solved_status("bridge-and-torch-night", solved=False, student_id="stu_a", conn=self.conn)
        self.assertEqual(r3["summary"]["solved_count"], 1)

        # Unknown puzzle returns 404
        with self.assertRaises(InterviewPuzzlesError) as ctx:
            set_puzzle_solved_status("nonexistent-puzzle", solved=True, student_id="stu_a", conn=self.conn)
        self.assertEqual(ctx.exception.status_code, 404)

        # Session fallback works when anonymous
        sess = {}
        set_puzzle_solved_status("45-minutes-two-ropes", solved=True, student_id=None, session_store=sess)
        sess_state = get_puzzles_for_student(student_id=None, session_store=sess)
        self.assertEqual(sess_state["summary"]["solved_count"], 1)


class TestInterviewPuzzlesUIAndWiring(unittest.TestCase):
    def test_template_hides_solution_and_wires_blueprint_and_nav(self) -> None:
        html = (REPO_ROOT / "templates" / "interview_puzzles.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "interview_puzzles.js").read_text(encoding="utf-8")
        bp = (REPO_ROOT / "blueprints" / "interview_puzzles.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")

        # Initial HTML does not embed puzzle.solution directly
        self.assertNotIn("puzzle.solution", html)
        self.assertIn('id="puzzleSolutionBox-{{ puzzle.id }}" class="d-none"', html)
        self.assertIn("btn-puzzle-hint", html)
        self.assertIn("btn-reveal-solution", html)
        self.assertIn("btn-toggle-puzzle-solved", html)

        self.assertIn("/hint", js)
        self.assertIn("/reveal", js)
        self.assertIn("/solved", js)

        self.assertIn("/interview-puzzles", bp)
        self.assertIn("/api/interview-puzzles/<puzzle_id>/hint", bp)
        self.assertIn("/api/interview-puzzles/<puzzle_id>/reveal", bp)
        self.assertIn("/api/interview-puzzles/<puzzle_id>/solved", bp)

        self.assertIn("interview_puzzles_bp", init_src)
        self.assertIn("/interview-puzzles", index_html)


if __name__ == "__main__":
    unittest.main()
