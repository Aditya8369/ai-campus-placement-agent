import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch

import yaml

from scripts.check_duplicate_questions import (
    compute_text_similarity,
    find_duplicate_questions,
    get_default_similarity_threshold,
    main as cli_main,
    normalize_question_text,
    scan_question_files,
)


class QuestionDeduplicationIssue1800Tests(unittest.TestCase):
    def test_exact_near_and_distinct_questions_detected_cleanly(self):
        questions = [
            {"id": "q1", "text": "What is the time complexity of binary search in a sorted array?"},
            {"id": "q2", "text": "  what is the time complexity of binary search in a sorted array?!  "},
            {"id": "q3", "text": "What is the time complexity of binary search on sorted arrays?"},
            {"id": "q4", "text": "Explain how ACID transactions maintain isolation in PostgreSQL."},
        ]

        report = find_duplicate_questions(questions, threshold=0.85)
        self.assertEqual(report["total_questions"], 4)
        self.assertEqual(report["exact_count"], 1)
        self.assertEqual(report["near_count"], 2)  # q1-q3 and q2-q3 both ~0.91

        exact = report["exact_duplicates"][0]
        self.assertEqual(exact["similarity"], 1.0)
        self.assertEqual({exact["question_a"]["id"], exact["question_b"]["id"]}, {"q1", "q2"})

        for near in report["near_duplicates"]:
            self.assertGreaterEqual(near["similarity"], 0.85)
            self.assertLess(near["similarity"], 1.0)

        distinct_pairs = [
            f for f in report["findings"] if "q4" in (f["question_a"]["id"], f["question_b"]["id"])
        ]
        self.assertEqual(distinct_pairs, [])

    def test_distinct_questions_and_normalization(self):
        self.assertEqual(
            normalize_question_text("  Hello,   WORLD!!  "),
            "hello world",
        )
        sim_distinct = compute_text_similarity(
            "Explain TCP three-way handshake in networking.",
            "How does a B-tree index improve SQL range queries?",
        )
        self.assertLess(sim_distinct, 0.5)

        questions = [
            {"id": "d1", "text": "Explain TCP three-way handshake in networking."},
            {"id": "d2", "text": "How does a B-tree index improve SQL range queries?"},
        ]
        report = find_duplicate_questions(questions, threshold=0.85)
        self.assertEqual(report["total_findings"], 0)

    def test_configurable_similarity_threshold_and_validation(self):
        questions = [
            {"id": "a1", "text": "Which HTTP method is idempotent when updating an entire resource?"},
            {"id": "a2", "text": "Which HTTP verb is considered idempotent when replacing a full resource?"},
        ]

        strict_report = find_duplicate_questions(questions, threshold=0.95)
        relaxed_report = find_duplicate_questions(questions, threshold=0.70)
        self.assertEqual(strict_report["total_findings"], 0)
        self.assertEqual(relaxed_report["near_count"], 1)

        with patch.dict(os.environ, {"QUESTION_SIMILARITY_THRESHOLD": "0.72"}):
            self.assertEqual(get_default_similarity_threshold(), 0.72)

        with self.assertRaises(ValueError):
            get_default_similarity_threshold(0.0)
        with self.assertRaises(ValueError):
            get_default_similarity_threshold(1.2)

    def test_output_prediction_distinct_code_snippets_not_false_positives(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            sample = pathlib.Path(tmpdir) / "output_q.json"
            sample.write_text(
                json.dumps(
                    {
                        "questions": [
                            {
                                "id": "out-1",
                                "prompt": "What is the output of this Python snippet?",
                                "code_snippet": "x = [1, 2, 3]\nprint(x[::-1])",
                            },
                            {
                                "id": "out-2",
                                "prompt": "What is the output of this Python snippet?",
                                "code_snippet": "d = {'alpha': 10, 'beta': 20}\nprint(sorted(d.keys()))",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            report = scan_question_files([sample], threshold=0.85)
            self.assertEqual(report["total_questions"], 2)
            self.assertEqual(report["total_findings"], 0)

    def test_cli_warns_with_exit_zero_and_supports_fail_flag_and_ci_workflow(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            qfile = pathlib.Path(tmpdir) / "questions.json"
            qfile.write_text(
                json.dumps(
                    [
                        {"id": "1", "question": "Define deadlock in operating systems."},
                        {"id": "2", "question": "Define deadlock in operating system."},
                    ]
                ),
                encoding="utf-8",
            )
            # Warning mode returns 0 even when duplicates exist
            warn_rc = cli_main(["--files", str(qfile), "--threshold", "0.85"])
            self.assertEqual(warn_rc, 0)

            # Strict fail mode returns 1
            fail_rc = cli_main(["--files", str(qfile), "--threshold", "0.85", "--fail-on-duplicates"])
            self.assertEqual(fail_rc, 1)

        wf_path = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "question-dedup-warning.yml"
        wf_data = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
        self.assertIn("check-duplicate-questions", wf_data["jobs"])
        steps_run = "\n".join(s.get("run", "") for s in wf_data["jobs"]["check-duplicate-questions"]["steps"])
        self.assertIn("scripts/check_duplicate_questions.py", steps_run)


if __name__ == "__main__":
    unittest.main()
