"""Tests for utils.temp_upload_cleanup."""

import os
import tempfile
import time
import unittest

from utils.temp_upload_cleanup import (
    CleanupReport,
    managed_temp_upload,
    safe_remove_file,
    sweep_orphaned_temp_uploads,
)


class TestTempUploadCleanup(unittest.TestCase):
    """Unit tests for temporary upload cleanup after interrupted requests."""

    def test_managed_temp_upload_removes_file_after_normal_exit(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            created_path = ""
            with managed_temp_upload(b"resume bytes", suffix=".pdf", directory=tmpdir) as path:
                created_path = path
                self.assertTrue(os.path.exists(path))
            self.assertFalse(os.path.exists(created_path))

    def test_managed_temp_upload_removes_file_on_exception(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            created_path = ""
            with self.assertRaises(RuntimeError):
                with managed_temp_upload(b"resume bytes", suffix=".pdf", directory=tmpdir) as path:
                    created_path = path
                    self.assertTrue(os.path.exists(path))
                    raise RuntimeError("Simulated interrupted request")
            self.assertFalse(os.path.exists(created_path))

    def test_sweep_orphaned_temp_uploads_removes_only_stale_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            stale_file = os.path.join(tmpdir, "resume_upload_old.pdf")
            fresh_file = os.path.join(tmpdir, "resume_upload_new.pdf")
            unrelated_file = os.path.join(tmpdir, "other.txt")

            for p in (stale_file, fresh_file, unrelated_file):
                with open(p, "wb") as f:
                    f.write(b"data")

            now = time.time()
            os.utime(stale_file, (now - 3600, now - 3600))
            os.utime(fresh_file, (now - 10, now - 10))

            report = sweep_orphaned_temp_uploads(tmpdir, max_age_seconds=1800, now=now)
            self.assertIsInstance(report, CleanupReport)
            self.assertEqual(report.scanned, 2)
            self.assertEqual(report.removed, 1)
            self.assertEqual(report.skipped_recent, 1)
            self.assertFalse(os.path.exists(stale_file))
            self.assertTrue(os.path.exists(fresh_file))
            self.assertTrue(os.path.exists(unrelated_file))

    def test_safe_remove_file_handles_missing_path(self):
        self.assertFalse(safe_remove_file(""))
        self.assertFalse(safe_remove_file("nonexistent_file_xyz_123.tmp"))


if __name__ == "__main__":
    unittest.main()
