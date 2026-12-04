import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.dsa_checklist_service import (
    build_checklist_view,
    export_progress_json,
    load_dsa_topics,
    validate_and_restore_progress,
)


class TestDSAChecklistService(unittest.TestCase):
    def test_loads_core_topics_and_highlights_role_priorities(self):
        view = build_checklist_view(
            statuses={"arrays": "confident", "trees": "in_progress"},
            selected_role="backend",
        )
        topic_ids = {t["id"] for t in view["topics"]}
        for expected in ("arrays", "strings", "linked_lists", "trees", "graphs", "dynamic_programming"):
            self.assertIn(expected, topic_ids)

        by_id = {t["id"]: t for t in view["topics"]}
        self.assertEqual(by_id["arrays"]["status"], "confident")
        self.assertEqual(by_id["trees"]["status"], "in_progress")
        self.assertEqual(by_id["graphs"]["status"], "not_started")
        self.assertTrue(by_id["graphs"]["is_priority"])
        self.assertFalse(by_id["dynamic_programming"]["is_priority"])

        self.assertEqual(view["summary"]["confident_count"], 1)
        self.assertEqual(view["summary"]["in_progress_count"], 1)
        self.assertGreater(view["summary"]["progress_percentage"], 0)

    def test_new_topic_added_through_data_file_only(self):
        base_data = load_dsa_topics()
        custom_data = {
            "roles": base_data["roles"],
            "topics": list(base_data["topics"]) + [
                {
                    "id": "tries",
                    "name": "Tries & Prefix Trees",
                    "description": "Autocomplete and prefix search.",
                    "priority_roles": ["sde"],
                    "estimated_problems": 6,
                    "subtopics": ["Trie Insert/Search"],
                }
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(custom_data, tmp)
            tmp_path = Path(tmp.name)

        try:
            view = build_checklist_view(selected_role="sde", data_path=tmp_path)
            ids = [t["id"] for t in view["topics"]]
            self.assertIn("tries", ids)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_export_and_restore_brings_back_all_statuses(self):
        original_statuses = {
            "arrays": "confident",
            "strings": "confident",
            "linked_lists": "in_progress",
            "dynamic_programming": "in_progress",
        }
        exported = export_progress_json(statuses=original_statuses, selected_role="data_science")
        raw_json = json.dumps(exported)

        restored = validate_and_restore_progress(raw_json, current_statuses={})
        self.assertTrue(restored["success"])
        self.assertEqual(restored["selected_role"], "data_science")
        for k, v in original_statuses.items():
            self.assertEqual(restored["statuses"][k], v)

    def test_invalid_files_show_error_and_preserve_current_progress(self):
        current = {"arrays": "confident", "graphs": "in_progress"}

        # 1. Malformed JSON
        res_bad_json = validate_and_restore_progress("{not valid json", current_statuses=current)
        self.assertFalse(res_bad_json["success"])
        self.assertIn("Invalid JSON", res_bad_json["error"])
        self.assertEqual(res_bad_json["statuses"], current)

        # 2. Missing statuses object
        res_missing = validate_and_restore_progress(
            json.dumps({"type": "dsa_topic_checklist_progress"}),
            current_statuses=current,
        )
        self.assertFalse(res_missing["success"])
        self.assertIn("statuses", res_missing["error"])
        self.assertEqual(res_missing["statuses"], current)

        # 3. Invalid status value
        res_bad_status = validate_and_restore_progress(
            json.dumps({
                "type": "dsa_topic_checklist_progress",
                "statuses": {"arrays": "mastered_invalid"},
            }),
            current_statuses=current,
        )
        self.assertFalse(res_bad_status["success"])
        self.assertIn("Invalid status", res_bad_status["error"])
        self.assertEqual(res_bad_status["statuses"], current)


if __name__ == "__main__":
    unittest.main()
