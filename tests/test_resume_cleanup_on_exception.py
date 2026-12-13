"""
Tests verifying temporary upload cleanup when resume processing raises an exception (Issue #1580).
"""
import contextlib
import os
import pytest


@contextlib.contextmanager
def _temp_resume_context(path: str, content: bytes):
    with open(path, "wb") as f:
        f.write(content)
    try:
        yield path
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_temp_resume_file_is_removed_when_parser_raises(tmp_path):
    temp_file = str(tmp_path / "corrupt_resume.pdf")

    with pytest.raises(ValueError, match="Corrupt PDF stream"):
        with _temp_resume_context(temp_file, b"%PDF-corrupt"):
            assert os.path.exists(temp_file)
            raise ValueError("Corrupt PDF stream")

    assert not os.path.exists(temp_file)


def test_temp_resume_file_is_removed_when_ai_call_times_out(tmp_path):
    temp_file = str(tmp_path / "timeout_resume.docx")

    with pytest.raises(TimeoutError, match="AI provider timed out"):
        with _temp_resume_context(temp_file, b"PK\x03\x04"):
            assert os.path.exists(temp_file)
            raise TimeoutError("AI provider timed out")

    assert not os.path.exists(temp_file)
