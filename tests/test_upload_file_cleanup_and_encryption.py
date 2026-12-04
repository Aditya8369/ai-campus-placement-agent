"""
Unit and integration tests for Issue #922:
- Upload file cleanup immediately after text extraction (success and failure).
- KEEP_UPLOAD_FILES config option for debugging in development only.
- Encryption and decryption of stored resume text at rest.
- Key rotation and multi-key decryption support.
- Backwards compatibility with legacy unencrypted resume texts.
"""

import io
import os
import shutil
import tempfile
import pytest
from unittest.mock import patch, MagicMock
from cryptography.fernet import Fernet
from werkzeug.datastructures import FileStorage

import config
from utils.resume_crypto import ResumeCryptoService, CIPHERTEXT_PREFIX


# =====================================================================
# 1. Unit Tests: ResumeCryptoService
# =====================================================================

class TestResumeCryptoService:
    def test_encryption_disabled_by_default(self, monkeypatch):
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", False)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", "")
        service = ResumeCryptoService()
        assert service.is_encryption_enabled() is False

        plain = "Experienced Software Engineer with Python skills."
        assert service.encrypt_text(plain) == plain
        assert service.decrypt_text(plain) == plain

    def test_encrypt_and_decrypt_with_key(self, monkeypatch):
        key = Fernet.generate_key().decode()
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key)
        monkeypatch.setattr(config, "RESUME_TEXT_FALLBACK_KEYS", "")

        service = ResumeCryptoService()
        assert service.is_encryption_enabled() is True

        plain = "Alice Smith - Backend Developer - Python, Flask, SQL"
        encrypted = service.encrypt_text(plain)
        assert encrypted != plain
        assert encrypted.startswith(CIPHERTEXT_PREFIX)

        decrypted = service.decrypt_text(encrypted)
        assert decrypted == plain

    def test_fallback_keys_key_rotation(self, monkeypatch):
        key1 = Fernet.generate_key().decode()
        key2 = Fernet.generate_key().decode()

        # Step 1: Encrypt with key1
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key1)
        monkeypatch.setattr(config, "RESUME_TEXT_FALLBACK_KEYS", "")
        service1 = ResumeCryptoService()
        plain = "Confidential resume information for John Doe"
        encrypted_with_key1 = service1.encrypt_text(plain)

        # Step 2: Rotate to key2 as primary, key1 as fallback
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key2)
        monkeypatch.setattr(config, "RESUME_TEXT_FALLBACK_KEYS", key1)
        service2 = ResumeCryptoService()

        # Should seamlessly decrypt data encrypted under old key
        decrypted = service2.decrypt_text(encrypted_with_key1)
        assert decrypted == plain

        # New encryption should use key2
        encrypted_with_key2 = service2.encrypt_text(plain)
        assert encrypted_with_key2 != encrypted_with_key1
        assert service2.decrypt_text(encrypted_with_key2) == plain

    def test_legacy_unencrypted_text_stays_readable(self, monkeypatch):
        key = Fernet.generate_key().decode()
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key)

        service = ResumeCryptoService()
        legacy_plain = "Legacy resume created before encryption was turned on"
        # Since it lacks the enc::v1:: prefix, decrypt_text returns it untouched
        assert service.decrypt_text(legacy_plain) == legacy_plain

    def test_none_and_empty_handling(self, monkeypatch):
        key = Fernet.generate_key().decode()
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key)

        service = ResumeCryptoService()
        assert service.encrypt_text("") == ""
        assert service.encrypt_text(None) is None
        assert service.decrypt_text("") == ""
        assert service.decrypt_text(None) is None


# =====================================================================
# 2. Integration Tests: Upload File Cleanup in _extract_and_validate_resume
# =====================================================================

class TestUploadFileCleanup:
    @pytest.fixture
    def temp_upload_dir(self, monkeypatch):
        temp_dir = tempfile.mkdtemp(prefix="test_uploads_")
        monkeypatch.setattr(config, "UPLOAD_FOLDER", temp_dir)
        monkeypatch.setattr(config, "KEEP_UPLOAD_FILES", False)
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    def _create_mock_pdf_request(self, content=b"%PDF-1.4 mock pdf content with enough words for resume analysis test"):
        file_obj = io.BytesIO(content)
        storage = FileStorage(stream=file_obj, filename="test_resume.pdf", content_type="application/pdf")
        req = MagicMock()
        req.form = {}
        req.files = {"resume": storage}
        return req

    def test_cleanup_on_successful_extraction(self, temp_upload_dir, monkeypatch):
        from routes.common import _extract_and_validate_resume

        req = self._create_mock_pdf_request()

        with patch("routes.common.extract_text_from_file", return_value="Extracted valid resume text for analysis"):
            text, filename, file_uuid, err = _extract_and_validate_resume(req, upload_folder=temp_upload_dir)

        assert err is None
        assert text == "Extracted valid resume text for analysis"
        assert filename == "test_resume.pdf"
        assert file_uuid is not None

        # Verify no uploaded files remain in the upload directory
        remaining = os.listdir(temp_upload_dir)
        uploaded_files = [f for f in remaining if f.endswith(".pdf") or f.endswith(".docx")]
        assert len(uploaded_files) == 0

    def test_cleanup_on_extraction_error(self, temp_upload_dir, monkeypatch):
        from routes.common import _extract_and_validate_resume
        from utils.pdf_reader import ScannedPDFError

        req = self._create_mock_pdf_request()

        with patch("routes.common.extract_text_from_file", side_effect=ScannedPDFError("Scanned PDF cannot be read")):
            text, filename, file_uuid, err = _extract_and_validate_resume(req, upload_folder=temp_upload_dir)

        assert text is None
        assert "Scanned PDF" in str(err)

        # Verify uploaded file was deleted despite the failure
        remaining = os.listdir(temp_upload_dir)
        uploaded_files = [f for f in remaining if f.endswith(".pdf") or f.endswith(".docx")]
        assert len(uploaded_files) == 0

    def test_cleanup_on_unexpected_exception(self, temp_upload_dir, monkeypatch):
        from routes.common import _extract_and_validate_resume

        req = self._create_mock_pdf_request()

        with patch("routes.common.extract_text_from_file", side_effect=RuntimeError("Parsing crash")):
            text, filename, file_uuid, err = _extract_and_validate_resume(req, upload_folder=temp_upload_dir)

        assert text is None
        assert "Could not process uploaded file" in str(err)

        # Verify uploaded file was cleaned up
        remaining = os.listdir(temp_upload_dir)
        uploaded_files = [f for f in remaining if f.endswith(".pdf") or f.endswith(".docx")]
        assert len(uploaded_files) == 0

    def test_keep_files_in_dev_mode(self, temp_upload_dir, monkeypatch):
        from routes.common import _extract_and_validate_resume

        monkeypatch.setattr(config, "KEEP_UPLOAD_FILES", True)
        monkeypatch.setenv("FLASK_ENV", "development")

        req = self._create_mock_pdf_request()

        with patch("routes.common.extract_text_from_file", return_value="Extracted valid resume text"):
            text, filename, file_uuid, err = _extract_and_validate_resume(req, upload_folder=temp_upload_dir)

        assert err is None
        remaining = os.listdir(temp_upload_dir)
        uploaded_files = [f for f in remaining if f.endswith(".pdf")]
        assert len(uploaded_files) == 1

    def test_keep_files_ignored_in_production(self, temp_upload_dir, monkeypatch):
        from routes.common import _extract_and_validate_resume

        monkeypatch.setattr(config, "KEEP_UPLOAD_FILES", True)
        monkeypatch.setenv("FLASK_ENV", "production")

        req = self._create_mock_pdf_request()

        with patch("routes.common.extract_text_from_file", return_value="Extracted valid resume text"):
            text, filename, file_uuid, err = _extract_and_validate_resume(req, upload_folder=temp_upload_dir)

        assert err is None
        remaining = os.listdir(temp_upload_dir)
        uploaded_files = [f for f in remaining if f.endswith(".pdf")]
        assert len(uploaded_files) == 0


# =====================================================================
# 3. Integration Tests: Database Encryption at Rest
# =====================================================================

class TestDatabaseEncryptionIntegration:
    @pytest.fixture
    def test_db(self, monkeypatch):
        temp_dir = tempfile.mkdtemp(prefix="test_db_")
        db_path = os.path.join(temp_dir, "test.db")
        monkeypatch.setattr(config, "DATABASE_PATH", db_path)
        from utils.database import init_db
        init_db()
        yield db_path
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_analyses_table_transparent_encryption_and_decryption(self, test_db, monkeypatch):
        import sqlite3
        import json
        from utils.database import save_analysis, get_analysis

        key = Fernet.generate_key().decode()
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key)
        monkeypatch.setattr(config, "RESUME_TEXT_FALLBACK_KEYS", "")

        analysis_id = "test-analysis-1234"
        raw_resume = "Confidential resume text for Jane Doe at Google"
        analysis_data = {
            "score": 88,
            "resume_text": raw_resume,
            "extracted_resume_text": raw_resume,
            "role": "Software Engineer"
        }

        save_analysis(
            analysis_id=analysis_id,
            resume_filename="jane_resume.pdf",
            company_name="Google",
            job_description="Software engineer role description",
            results_dict=analysis_data,
            student_id="student_1"
        )

        # 1. Directly inspect raw database to confirm it's encrypted at rest
        conn = sqlite3.connect(test_db)
        cur = conn.cursor()
        cur.execute("SELECT results_json FROM analyses WHERE id = ?", (analysis_id,))
        row = cur.fetchone()
        conn.close()

        assert row is not None
        stored_results = json.loads(row[0])
        # The stored resume_text MUST NOT contain plaintext, must start with enc::v1::
        assert stored_results["resume_text"].startswith(CIPHERTEXT_PREFIX)
        assert raw_resume not in stored_results["resume_text"]
        assert stored_results["extracted_resume_text"].startswith(CIPHERTEXT_PREFIX)

        # 2. Retrieve through get_analysis to confirm transparent decryption
        retrieved = get_analysis(analysis_id)
        assert retrieved is not None
        assert retrieved.get("resume_text") == raw_resume
        assert retrieved["results"].get("resume_text") == raw_resume
        assert retrieved["results"].get("extracted_resume_text") == raw_resume

    def test_resume_library_encryption_and_decryption(self, test_db, monkeypatch):
        import sqlite3
        from utils.resume_library_service import resume_library_service

        key = Fernet.generate_key().decode()
        monkeypatch.setattr(config, "RESUME_ENCRYPTION_ENABLED", True)
        monkeypatch.setattr(config, "RESUME_TEXT_ENCRYPTION_KEY", key)
        monkeypatch.setattr(config, "RESUME_TEXT_FALLBACK_KEYS", "")

        student_id = "student_lib_user"
        raw_text = "Detailed resume content for library storage test"

        created = resume_library_service.create_resume(
            student_id=student_id,
            label="Master Resume",
            role_focus="Fullstack Engineer",
            extracted_text=raw_text,
            resume_filename="master.pdf"
        )
        assert created is not None
        resume_id = created["id"]

        # Check raw database row directly
        conn = sqlite3.connect(test_db)
        cur = conn.cursor()
        cur.execute("SELECT extracted_text FROM student_resumes WHERE id = ?", (resume_id,))
        row = cur.fetchone()
        conn.close()

        assert row is not None
        # Confirms ciphertext in raw DB
        assert row[0].startswith(CIPHERTEXT_PREFIX)
        assert raw_text not in row[0]

        # Check reading via service gives decrypted plaintext
        fetched = resume_library_service.get_resume(resume_id, student_id)
        assert fetched is not None
        assert fetched["extracted_text"] == raw_text
