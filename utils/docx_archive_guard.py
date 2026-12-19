"""
DOCX Archive Bomb & Oversized File Guard (utils/docx_archive_guard.py)
======================================================================
Inspects ZIP archive metadata (entry count, total uncompressed size, and
compression ratio) before opening DOCX files to prevent zip-bomb memory
exhaustion (#1284, #2071).
"""

import io
import os
import zipfile
from typing import Any, Dict, Optional, Tuple, Union

DEFAULT_MAX_ENTRIES = 500
DEFAULT_MAX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024  # 25 MB
DEFAULT_MAX_COMPRESSION_RATIO = 100.0


def get_docx_archive_limits() -> Tuple[int, int, float]:
    """Return configured (max_entries, max_uncompressed_bytes, max_compression_ratio)."""
    try:
        import config

        max_entries = int(getattr(config, "MAX_DOCX_ENTRIES", DEFAULT_MAX_ENTRIES))
        max_bytes = int(getattr(config, "MAX_DOCX_UNCOMPRESSED_BYTES", DEFAULT_MAX_UNCOMPRESSED_BYTES))
        max_ratio = float(getattr(config, "MAX_DOCX_COMPRESSION_RATIO", DEFAULT_MAX_COMPRESSION_RATIO))
    except Exception:
        max_entries = DEFAULT_MAX_ENTRIES
        max_bytes = DEFAULT_MAX_UNCOMPRESSED_BYTES
        max_ratio = DEFAULT_MAX_COMPRESSION_RATIO

    env_entries = os.getenv("MAX_DOCX_ENTRIES")
    if env_entries:
        try:
            max_entries = max(1, int(env_entries))
        except ValueError:
            pass
    env_bytes = os.getenv("MAX_DOCX_UNCOMPRESSED_BYTES") or os.getenv("MAX_DOCX_EXPANDED_BYTES")
    if env_bytes:
        try:
            max_bytes = max(1024, int(env_bytes))
        except ValueError:
            pass
    env_ratio = os.getenv("MAX_DOCX_COMPRESSION_RATIO")
    if env_ratio:
        try:
            max_ratio = max(1.0, float(env_ratio))
        except ValueError:
            pass

    return max_entries, max_bytes, max_ratio


def _open_zip_and_size(
    docx_source: Union[str, os.PathLike, bytes, bytearray, Any],
) -> Tuple[zipfile.ZipFile, int]:
    """Open ZIP archive and return (ZipFile, compressed_archive_size_bytes)."""
    if isinstance(docx_source, (bytes, bytearray)):
        raw = bytes(docx_source)
        return zipfile.ZipFile(io.BytesIO(raw), "r"), len(raw)
    if hasattr(docx_source, "read") and hasattr(docx_source, "seek"):
        pos = docx_source.tell() if hasattr(docx_source, "tell") else 0
        raw = docx_source.read()
        docx_source.seek(pos)
        return zipfile.ZipFile(io.BytesIO(raw), "r"), len(raw)
    path_str = os.fspath(docx_source)
    return zipfile.ZipFile(path_str, "r"), os.path.getsize(path_str)


def validate_docx_archive(
    docx_source: Union[str, os.PathLike, bytes, bytearray, Any],
    max_entries: Optional[int] = None,
    max_uncompressed_bytes: Optional[int] = None,
    max_compression_ratio: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Validates a DOCX archive's entry count, total uncompressed size, and
    compression ratio from ZIP central directory metadata before parsing XML.
    """
    cfg_entries, cfg_bytes, cfg_ratio = get_docx_archive_limits()
    effective_max_entries = cfg_entries if max_entries is None else int(max_entries)
    effective_max_bytes = cfg_bytes if max_uncompressed_bytes is None else int(max_uncompressed_bytes)
    effective_max_ratio = cfg_ratio if max_compression_ratio is None else float(max_compression_ratio)

    try:
        zf, archive_size_bytes = _open_zip_and_size(docx_source)
        with zf:
            infos = zf.infolist()
            entry_count = len(infos)
            if entry_count > effective_max_entries:
                return {
                    "safe": False,
                    "reason": "too_many_entries",
                    "entry_count": entry_count,
                    "max_entries": effective_max_entries,
                    "message": (
                        f"This document contains too many internal files ({entry_count} > {effective_max_entries}) "
                        "and cannot be processed safely."
                    ),
                }

            total_uncompressed = sum(max(0, info.file_size) for info in infos)
            if total_uncompressed > effective_max_bytes:
                limit_mb = round(effective_max_bytes / (1024 * 1024), 1)
                return {
                    "safe": False,
                    "reason": "oversized_uncompressed",
                    "entry_count": entry_count,
                    "total_uncompressed_bytes": total_uncompressed,
                    "max_uncompressed_bytes": effective_max_bytes,
                    "message": (
                        f"This document expands to an unusually large size ({total_uncompressed:,} bytes > "
                        f"{limit_mb} MB limit) and was stopped before using too much memory."
                    ),
                }

            compressed_denom = max(1, archive_size_bytes)
            overall_ratio = total_uncompressed / compressed_denom
            max_entry_ratio = max(
                (
                    info.file_size / max(1, info.compress_size)
                    for info in infos
                    if info.file_size > 2048
                ),
                default=0.0,
            )
            effective_ratio = max(overall_ratio, max_entry_ratio)
            if effective_ratio > effective_max_ratio:
                return {
                    "safe": False,
                    "reason": "excessive_compression_ratio",
                    "entry_count": entry_count,
                    "total_uncompressed_bytes": total_uncompressed,
                    "archive_size_bytes": archive_size_bytes,
                    "compression_ratio": round(effective_ratio, 2),
                    "max_compression_ratio": effective_max_ratio,
                    "message": (
                        f"This document expands abnormally ({effective_ratio:.1f}x > {effective_max_ratio:g}x "
                        "compression ratio limit) and was rejected before opening to protect system memory."
                    ),
                }

            return {
                "safe": True,
                "entry_count": entry_count,
                "total_uncompressed_bytes": total_uncompressed,
                "archive_size_bytes": archive_size_bytes,
                "compression_ratio": round(effective_ratio, 2),
            }
    except (zipfile.BadZipFile, OSError):
        return {
            "safe": False,
            "reason": "invalid_archive",
            "message": "The uploaded file is corrupted or not a valid or readable Word document (.docx).",
        }
