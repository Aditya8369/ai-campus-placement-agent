"""
Unit tests for Session Bundle Export, Import, Tamper Detection & Migration:
- Export excludes resume text by default and states so clearly
- Import restores trackers, journals, checklists, progress, and settings
- Merge vs replace modes behave accurately
- Invalid or tampered files are rejected without changing current session data
- Migration from older schema version (v1 -> v2) works
"""

import json
import os
import unittest

from utils.session_bundle_service import (
    CURRENT_SCHEMA_VERSION,
    SESSION_KEYS,
    export_session_bundle,
    import_session_bundle,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestSessionBundleService(unittest.TestCase):
    def _sample_session(self):
        return {
            SESSION_KEYS["trackers"]: [{"id": "t1", "company": "Acme", "status": "applied"}],
            SESSION_KEYS["journals"]: [{"id": "j1", "text": "Practiced DP trees"}],
            SESSION_KEYS["checklists"]: {
                "checked_ids": ["doc_10th_marksheet"],
                "custom_items": [{"id": "c1", "text": "Bonafide letter"}],
            },
            SESSION_KEYS["progress"]: {"dsa_done": 12, "mock_interviews": 2},
            SESSION_KEYS["settings"]: {"branch": "CSE", "graduation_year": 2027},
            "resume_text": "CONFIDENTIAL RESUME CONTENT",
        }

    def test_export_excludes_resume_text_by_default_and_has_schema_version(self):
        sess = self._sample_session()
        bundle = export_session_bundle(sess)

        self.assertEqual(bundle["schema_version"], CURRENT_SCHEMA_VERSION)
        self.assertFalse(bundle["resume_text_included"])
        self.assertIn("excluded", bundle["privacy_note"].lower())
        self.assertNotIn("resume_text", bundle["data"])
        self.assertNotIn("CONFIDENTIAL RESUME CONTENT", json.dumps(bundle))
        self.assertEqual(len(bundle["integrity_sha256"]), 64)

    def test_import_replace_and_merge_restore_every_feature(self):
        source = self._sample_session()
        exported_json = json.dumps(export_session_bundle(source))

        # Replace into empty session
        target_replace = {}
        ok, msg, meta = import_session_bundle(exported_json, target_replace, mode="replace")
        self.assertTrue(ok, msg)
        self.assertEqual(meta["mode"], "replace")
        self.assertEqual(target_replace[SESSION_KEYS["trackers"]], source[SESSION_KEYS["trackers"]])
        self.assertEqual(target_replace[SESSION_KEYS["journals"]], source[SESSION_KEYS["journals"]])
        self.assertEqual(target_replace[SESSION_KEYS["checklists"]], source[SESSION_KEYS["checklists"]])
        self.assertEqual(target_replace[SESSION_KEYS["progress"]], source[SESSION_KEYS["progress"]])
        self.assertEqual(target_replace[SESSION_KEYS["settings"]], source[SESSION_KEYS["settings"]])

        # Merge into existing session preserves existing + adds imported
        target_merge = {
            SESSION_KEYS["trackers"]: [{"id": "t0", "company": "ExistingCo", "status": "sent"}],
            SESSION_KEYS["journals"]: [{"id": "j0", "text": "Existing note"}],
            SESSION_KEYS["checklists"]: {"checked_ids": ["doc_college_id"], "custom_items": []},
            SESSION_KEYS["progress"]: {"aptitude_done": 5},
            SESSION_KEYS["settings"]: {"goals": "Target SDE"},
        }
        ok2, msg2, _ = import_session_bundle(exported_json, target_merge, mode="merge")
        self.assertTrue(ok2, msg2)
        self.assertEqual(len(target_merge[SESSION_KEYS["trackers"]]), 2)
        self.assertEqual(len(target_merge[SESSION_KEYS["journals"]]), 2)
        self.assertEqual(
            set(target_merge[SESSION_KEYS["checklists"]]["checked_ids"]),
            {"doc_college_id", "doc_10th_marksheet"},
        )
        self.assertEqual(target_merge[SESSION_KEYS["progress"]]["aptitude_done"], 5)
        self.assertEqual(target_merge[SESSION_KEYS["progress"]]["dsa_done"], 12)
        self.assertEqual(target_merge[SESSION_KEYS["settings"]]["goals"], "Target SDE")
        self.assertEqual(target_merge[SESSION_KEYS["settings"]]["branch"], "CSE")

    def test_invalid_or_tampered_files_rejected_without_changing_current_data(self):
        current = {
            SESSION_KEYS["trackers"]: [{"id": "keep", "company": "KeepCorp"}],
            SESSION_KEYS["settings"]: {"branch": "IT"},
        }
        snapshot = json.dumps(current, sort_keys=True)

        # 1. Tampered payload (data modified after checksum computed)
        bundle = export_session_bundle(self._sample_session())
        bundle["data"]["settings"]["branch"] = "HACKED"
        ok1, err1, _ = import_session_bundle(json.dumps(bundle), current, mode="replace")
        self.assertFalse(ok1)
        self.assertIn("tampered", err1.lower())
        self.assertEqual(json.dumps(current, sort_keys=True), snapshot)

        # 2. Invalid JSON
        ok2, _, _ = import_session_bundle("{bad json", current, mode="replace")
        self.assertFalse(ok2)
        self.assertEqual(json.dumps(current, sort_keys=True), snapshot)

        # 3. Unsupported future schema version
        future = json.dumps({"schema_version": 999, "data": {}})
        ok3, err3, _ = import_session_bundle(future, current, mode="replace")
        self.assertFalse(ok3)
        self.assertIn("Unsupported schema_version", err3)
        self.assertEqual(json.dumps(current, sort_keys=True), snapshot)

    def test_migration_from_v1_schema_restores_all_features(self):
        v1_bundle = {
            "schema_version": 1,
            "data": {
                "applications_tracker": [{"id": "app1", "company": "Zoho"}],
                "journal_entries": ["Solved 10 array problems"],
                "checklist_ticks": ["doc_10th_marksheet", "doc_govt_id"],
                "progress": {"streak": 4},
                "settings": {"branch": "ECE"},
            },
        }
        target = {}
        ok, msg, meta = import_session_bundle(json.dumps(v1_bundle), target, mode="replace")
        self.assertTrue(ok, msg)
        self.assertEqual(meta["migrated_from"], 1)
        self.assertEqual(meta["schema_version"], CURRENT_SCHEMA_VERSION)
        self.assertEqual(target[SESSION_KEYS["trackers"]][0]["company"], "Zoho")
        self.assertEqual(target[SESSION_KEYS["journals"]][0]["text"], "Solved 10 array problems")
        self.assertEqual(
            target[SESSION_KEYS["checklists"]]["checked_ids"],
            ["doc_10th_marksheet", "doc_govt_id"],
        )
        self.assertEqual(target[SESSION_KEYS["progress"]]["streak"], 4)
        self.assertEqual(target[SESSION_KEYS["settings"]]["branch"], "ECE")

    def test_routes_and_template_exist(self):
        with open(os.path.join(REPO_ROOT, "routes", "auth.py"), "r", encoding="utf-8") as f:
            auth_src = f.read()
        for route in ("/settings/session-backup", "/api/session/bundle/export", "/api/session/bundle/import"):
            self.assertIn(route, auth_src)

        with open(os.path.join(REPO_ROOT, "templates", "session_backup.html"), "r", encoding="utf-8") as f:
            tmpl = f.read()
        self.assertIn("importModeMerge", tmpl)
        self.assertIn("importModeReplace", tmpl)
        self.assertIn("resumeExclusionNote", tmpl)


if __name__ == "__main__":
    unittest.main()
