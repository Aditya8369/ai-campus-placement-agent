"""
Tests for restricting upload handling to safe temporary storage locations (Issue #1587).
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from utils.safe_temp_upload import (
    UnsafeUploadPathError,
    managed_temp_upload,
    resolve_safe_upload_path,
    validate_existing_temp_path,
)


def test_resolve_safe_upload_path_stays_inside_temp_dir(tmp_path):
    temp_dir = str(tmp_path / "uploads")
    resolved = resolve_safe_upload_path(temp_dir, "../../etc/passwd/resume.pdf")
    assert os.path.commonpath([os.path.realpath(temp_dir), resolved]) == os.path.realpath(temp_dir)
    assert resolved.endswith(".pdf")


def test_disallowed_extension_and_outside_path_rejected(tmp_path):
    temp_dir = str(tmp_path / "uploads")
    os.makedirs(temp_dir, exist_ok=True)

    with pytest.raises(UnsafeUploadPathError, match="Unsupported upload extension"):
        resolve_safe_upload_path(temp_dir, "payload.exe")

    outside = str(tmp_path / "outside.pdf")
    with pytest.raises(UnsafeUploadPathError, match="outside the allowed"):
        validate_existing_temp_path(temp_dir, outside)


def test_managed_temp_upload_cleans_up_even_on_exception(tmp_path):
    temp_dir = str(tmp_path / "uploads")
    captured_path = None

    with pytest.raises(RuntimeError, match="parse failure"):
        with managed_temp_upload(temp_dir, "resume.pdf", b"%PDF-1.4") as path:
            captured_path = path
            assert os.path.exists(path)
            raise RuntimeError("parse failure")

    assert captured_path is not None
    assert not os.path.exists(captured_path)
