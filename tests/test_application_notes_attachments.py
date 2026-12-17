"""Tests for utils.application_notes_attachments."""

import unittest

from utils.application_notes_attachments import attach_note_and_file_metadata


class TestApplicationNotesAttachments(unittest.TestCase):
    """Unit tests for application notes and attachments."""

    def test_attaches_note_and_valid_file_and_rejects_executable(self):
        app = {"id": "a1", "company": "Acme"}
        updated = attach_note_and_file_metadata(app, note="Follow up Friday", attachment_filename="cover_letter.pdf")
        self.assertEqual(updated["note"], "Follow up Friday")
        self.assertEqual(updated["attachments"], ["cover_letter.pdf"])
        with self.assertRaises(ValueError):
            attach_note_and_file_metadata(app, attachment_filename="malware.exe")


if __name__ == "__main__":
    unittest.main()
