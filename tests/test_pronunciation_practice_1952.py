"""
Tests for Pronunciation & Self-Intro Audio Practice (#1952):
- Curated commonly mispronounced technical terms & self-intro lines in data/pronunciation_terms.json
- Custom name & term persistence per student and session
- Browser TTS supports normal (1.0x) and slow (0.65x) speeds
- Recording stays strictly in the browser (no audio upload endpoints or FormData/blob uploads)
- Unsupported browser messages for Web Speech / MediaRecorder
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


class TestPronunciationPracticeDatasetAndCustomTerms(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self._tmpdir.name, "pronunciation_test.db")
        self.conn = sqlite3.connect(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_curated_terms_include_common_technical_mispronunciations(self) -> None:
        from utils.pronunciation_practice import DATA_FILE_PATH, load_curated_pronunciation_terms

        self.assertTrue(DATA_FILE_PATH.exists())
        catalog = load_curated_pronunciation_terms()
        terms = catalog["terms"]
        self.assertGreaterEqual(len(terms), 12)

        term_ids = {t["id"] for t in terms}
        self.assertTrue({"kubernetes", "nginx", "postgresql", "cache", "deque"}.issubset(term_ids))
        for item in terms:
            self.assertTrue(item.get("term"))
            self.assertTrue(item.get("phonetic"))
            self.assertTrue(item.get("spoken_text"))
            self.assertTrue(item.get("category"))
        self.assertGreaterEqual(len(catalog.get("self_intro_prompts", [])), 2)

    def test_student_can_add_and_delete_own_name_or_custom_terms(self) -> None:
        from utils.pronunciation_practice import (
            PronunciationPracticeError,
            add_custom_pronunciation_term,
            delete_custom_pronunciation_term,
            get_pronunciation_practice_state,
        )

        # Validation rejects empty term
        with self.assertRaises(PronunciationPracticeError):
            add_custom_pronunciation_term("   ", student_id="stu_1", conn=self.conn)

        created = add_custom_pronunciation_term(
            term="Chandan Varshney",
            phonetic="CHAN-dun VARSH-nay",
            category="My Name",
            student_id="stu_1",
            conn=self.conn,
        )
        self.assertTrue(created["persisted_to_db"])
        term_id = created["term"]["id"]

        # Fresh connection verifies persistence & student isolation
        fresh_conn = sqlite3.connect(self.db_path)
        try:
            state_1 = get_pronunciation_practice_state(student_id="stu_1", conn=fresh_conn)
            self.assertEqual([t["term"] for t in state_1["custom_terms"]], ["Chandan Varshney"])

            state_2 = get_pronunciation_practice_state(student_id="stu_2", conn=fresh_conn)
            self.assertEqual(state_2["custom_terms"], [])
        finally:
            fresh_conn.close()

        # Non-owner cannot delete stu_1's term
        self.assertFalse(delete_custom_pronunciation_term(term_id, student_id="stu_2", conn=self.conn))
        self.assertTrue(delete_custom_pronunciation_term(term_id, student_id="stu_1", conn=self.conn))
        self.assertEqual(get_pronunciation_practice_state(student_id="stu_1", conn=self.conn)["custom_terms"], [])

        # Session fallback when student_id is None
        sess = {}
        sess_res = add_custom_pronunciation_term("Kafka", phonetic="KAF-kah", student_id=None, session_store=sess)
        self.assertFalse(sess_res["persisted_to_db"])
        self.assertEqual(len(get_pronunciation_practice_state(student_id=None, session_store=sess)["custom_terms"]), 1)


class TestPronunciationPracticeClientAndBlueprintWiring(unittest.TestCase):
    def test_normal_and_slow_speed_client_only_recording_and_unsupported_messages(self) -> None:
        html = (REPO_ROOT / "templates" / "pronunciation_practice.html").read_text(encoding="utf-8")
        js = (REPO_ROOT / "static" / "js" / "pronunciation_practice.js").read_text(encoding="utf-8")
        bp = (REPO_ROOT / "blueprints" / "pronunciation_practice.py").read_text(encoding="utf-8")
        init_src = (REPO_ROOT / "routes" / "__init__.py").read_text(encoding="utf-8")
        index_html = (REPO_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
        intro_html = (REPO_ROOT / "templates" / "intro_builder.html").read_text(encoding="utf-8")

        # Normal and slow playback controls
        self.assertIn("NORMAL_RATE = 1.0", js)
        self.assertIn("SLOW_RATE = 0.65", js)
        self.assertIn("speechSynthesis", js)
        self.assertIn("SpeechSynthesisUtterance", js)
        self.assertIn("Normal (1.0x)", html)
        self.assertIn("Slow (0.65x)", html)

        # Browser-only recording stays in client memory (no FormData or audio upload)
        self.assertIn("MediaRecorder", js)
        self.assertIn("URL.createObjectURL", js)
        self.assertNotIn("FormData", js)
        self.assertNotIn("upload", bp.lower().replace("no audio files are uploaded", ""))
        self.assertIn("Recordings stay in your browser (never uploaded)", html)

        # Clear unsupported browser messages
        self.assertIn("ttsUnsupportedAlert", html)
        self.assertIn("recordingUnsupportedAlert", html)
        self.assertIn("Text-to-Speech Unavailable:", html)
        self.assertIn("Recording Unavailable:", html)
        self.assertIn("isTtsSupported", js)
        self.assertIn("isRecordingSupported", js)

        # Custom name/term addition UI & blueprint routing
        self.assertIn("customTermForm", html)
        self.assertIn("/pronunciation-practice", bp)
        self.assertIn("/api/pronunciation-practice/terms", bp)
        self.assertIn("pronunciation_practice_bp", init_src)
        self.assertIn("/pronunciation-practice", index_html)
        self.assertIn("/pronunciation-practice", intro_html)


if __name__ == "__main__":
    unittest.main()
