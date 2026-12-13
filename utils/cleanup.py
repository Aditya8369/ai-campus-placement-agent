from __future__ import annotations

import calendar
import datetime as dt
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import config

logger = logging.getLogger(__name__)


def _parse_utc_timestamp(value: Any) -> Optional[float]:
    """Parse SQLite TIMESTAMP or ISO-8601 strings into UTC epoch seconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = str(value).strip()
    if not text:
        return None

    # Handle trailing 'Z'
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"

    try:
        parsed = dt.datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.timestamp()
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            tm = time.strptime(text[:19], fmt)
            return float(calendar.timegm(tm))
        except ValueError:
            continue
    return None


def get_recent_session_file_references(
    retention_days: float,
    *,
    reference_time: Optional[float] = None,
) -> Tuple[Set[str], Set[str]]:
    """
    Collect filenames and analysis IDs tied to recent analyses, active interview
    sessions, or recent job applications so their uploads/reports are preserved.
    """
    recent_filenames: Set[str] = set()
    recent_analysis_ids: Set[str] = set()

    if retention_days <= 0:
        return recent_filenames, recent_analysis_ids

    now = time.time() if reference_time is None else float(reference_time)
    cutoff_epoch = now - (float(retention_days) * 86400.0)

    try:
        from utils.database import get_db_connection

        conn = get_db_connection()
    except Exception as exc:
        logger.debug("Skipping recent-session lookup (database unavailable): %s", exc)
        return recent_filenames, recent_analysis_ids

    try:
        cursor = conn.cursor()

        # Active/incomplete interview sessions always protect their linked analysis & upload
        active_interview_aids: Set[str] = set()
        try:
            cursor.execute("SELECT analysis_id FROM interviews WHERE completed = 0")
            for row in cursor.fetchall():
                aid = str(row["analysis_id"] or "").strip().lower()
                if aid:
                    active_interview_aids.add(aid)
                    recent_analysis_ids.add(aid)
        except Exception as exc:
            logger.debug("Unable to scan active interview sessions: %s", exc)

        # Recent analyses within the configured retention window
        try:
            cursor.execute("SELECT id, resume_filename, created_at FROM analyses")
            for row in cursor.fetchall():
                aid = str(row["id"] or "").strip().lower()
                fname = row["resume_filename"]
                created_epoch = _parse_utc_timestamp(row["created_at"])
                is_recent = created_epoch is not None and created_epoch >= cutoff_epoch
                if is_recent or (aid and aid in active_interview_aids):
                    if aid:
                        recent_analysis_ids.add(aid)
                    if fname:
                        recent_filenames.add(Path(str(fname)).name.lower())
        except Exception as exc:
            logger.debug("Unable to scan recent analyses for retention check: %s", exc)

        # Recent job applications referencing uploaded resumes
        try:
            cursor.execute("SELECT resume_filename, resume_analysis_id, application_date, created_at FROM job_applications")
            for row in cursor.fetchall():
                ts = _parse_utc_timestamp(row["created_at"]) or _parse_utc_timestamp(row["application_date"])
                if ts is not None and ts >= cutoff_epoch:
                    if row["resume_filename"]:
                        recent_filenames.add(Path(str(row["resume_filename"])).name.lower())
                    if row["resume_analysis_id"]:
                        recent_analysis_ids.add(str(row["resume_analysis_id"]).strip().lower())
        except Exception as exc:
            logger.debug("Unable to scan job_applications for retention check: %s", exc)
    finally:
        conn.close()

    return recent_filenames, recent_analysis_ids


def _is_file_protected_by_recent_session(
    file_path: Path,
    recent_filenames: Set[str],
    recent_analysis_ids: Set[str],
) -> bool:
    name_lower = file_path.name.lower()
    if name_lower in recent_filenames:
        return True
    for fn in recent_filenames:
        if fn and (name_lower == fn or name_lower.endswith(f"_{fn}")):
            return True
    for aid in recent_analysis_ids:
        if aid and len(aid) >= 4 and aid in name_lower:
            return True
    return False


def _resolve_folder_retention_seconds(
    folder_kind: str,
    max_age_hours: Optional[int],
    max_age_days: Optional[int],
) -> Tuple[Optional[float], float]:
    """Return (max_age_seconds_or_None_if_disabled, retention_days_float)."""
    if max_age_hours is not None:
        hours = max(0, int(max_age_hours))
        if hours == 0:
            return None, 0.0
        return float(hours * 3600), float(hours) / 24.0

    if max_age_days is not None:
        days = max(0, int(max_age_days))
        if days == 0:
            return None, 0.0
        return float(days * 86400), float(days)

    base_days = max(0, int(getattr(config, "FILE_RETENTION_DAYS", 7)))
    if folder_kind == "uploads":
        days = max(0, int(getattr(config, "UPLOAD_RETENTION_DAYS", base_days)))
    elif folder_kind == "reports":
        days = max(0, int(getattr(config, "REPORT_RETENTION_DAYS", base_days)))
    else:
        days = base_days

    if days == 0:
        return None, 0.0
    return float(days * 86400), float(days)


def cleanup_expired_files(
    max_age_hours: Optional[int] = None,
    dry_run: bool = False,
    *,
    max_age_days: Optional[int] = None,
    reference_time: Optional[float] = None,
    target_dirs: Optional[List[Path]] = None,
    preserve_recent_sessions: bool = True,
) -> Dict[str, Any]:
    """
    Scan uploads/ and reports/ and remove files older than the configured retention
    period while preserving dotfiles and any files tied to recent sessions.
    """
    now = time.time() if reference_time is None else float(reference_time)

    if target_dirs is not None:
        dir_specs = [("custom", Path(p)) for p in target_dirs]
    else:
        dir_specs = [
            ("uploads", Path(getattr(config, "UPLOAD_FOLDER", "uploads"))),
            ("reports", Path(getattr(config, "REPORT_FOLDER", "reports"))),
        ]

    # Compute session lookback window from longest configured retention window
    window_days = 0.0
    for kind, _ in dir_specs:
        _, folder_days = _resolve_folder_retention_seconds(kind, max_age_hours, max_age_days)
        window_days = max(window_days, folder_days)

    recent_filenames: Set[str] = set()
    recent_analysis_ids: Set[str] = set()
    if preserve_recent_sessions and window_days > 0:
        recent_filenames, recent_analysis_ids = get_recent_session_file_references(
            window_days,
            reference_time=now,
        )

    stats: Dict[str, Any] = {
        "files_scanned": 0,
        "files_removed": 0,
        "files_kept": 0,
        "files_kept_recent_session": 0,
        "bytes_reclaimed": 0,
        "removed_files": [],
        "kept_files": [],
        "retention_days": window_days,
        "dry_run": dry_run,
        "errors": [],
    }

    for kind, target_dir in dir_specs:
        if not target_dir.exists():
            continue

        max_age_seconds, _ = _resolve_folder_retention_seconds(kind, max_age_hours, max_age_days)
        if max_age_seconds is None:
            continue

        cutoff_time = now - max_age_seconds

        for file_path in sorted(target_dir.iterdir()):
            if not file_path.is_file() or file_path.name.startswith("."):
                continue

            stats["files_scanned"] += 1
            try:
                file_stat = file_path.stat()
                mtime = file_stat.st_mtime
                file_size = file_stat.st_size

                if mtime >= cutoff_time:
                    stats["files_kept"] += 1
                    stats["kept_files"].append(str(file_path))
                    continue

                if preserve_recent_sessions and _is_file_protected_by_recent_session(
                    file_path, recent_filenames, recent_analysis_ids
                ):
                    stats["files_kept"] += 1
                    stats["files_kept_recent_session"] += 1
                    stats["kept_files"].append(str(file_path))
                    continue

                if not dry_run:
                    file_path.unlink()
                    logger.info("Removed expired file: %s", file_path)
                stats["files_removed"] += 1
                stats["bytes_reclaimed"] += file_size
                stats["removed_files"].append(str(file_path))
            except Exception as exc:
                err_msg = f"Failed to process expired file {file_path}: {exc}"
                logger.error(err_msg)
                stats["errors"].append(err_msg)

    return stats


def cleanup_old_files(
    retention_days: Optional[int] = None,
    *,
    dry_run: bool = False,
    reference_time: Optional[float] = None,
    target_dirs: Optional[List[Path]] = None,
    preserve_recent_sessions: bool = True,
) -> Dict[str, Any]:
    """Alias for `cleanup_expired_files` configured explicitly in days."""
    return cleanup_expired_files(
        max_age_hours=None,
        max_age_days=retention_days,
        dry_run=dry_run,
        reference_time=reference_time,
        target_dirs=target_dirs,
        preserve_recent_sessions=preserve_recent_sessions,
    )


def cleanup_database_records(
    max_age_days: int = 30,
    dry_run: bool = False,
    *,
    reference_time: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Cleans up obsolete analysis and interview records older than max_age_days.
    Returns a dictionary of deleted record counts.
    """
    from utils.database import get_db_connection

    now = time.time() if reference_time is None else float(reference_time)
    cutoff_timestamp = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now - (max_age_days * 86400)))
    conn = get_db_connection()
    stats = {"analyses_scanned": 0, "analyses_purged": 0, "interviews_purged": 0}

    try:
        row = conn.execute("SELECT count(*) as cnt FROM analyses WHERE created_at < ?", (cutoff_timestamp,)).fetchone()
        stats["analyses_scanned"] = row["cnt"] if row else 0

        if not dry_run and stats["analyses_scanned"] > 0:
            conn.execute(
                "DELETE FROM interviews WHERE analysis_id IN (SELECT id FROM analyses WHERE created_at < ?)",
                (cutoff_timestamp,),
            )
            stats["interviews_purged"] = conn.total_changes

            cur = conn.execute("DELETE FROM analyses WHERE created_at < ?", (cutoff_timestamp,))
            stats["analyses_purged"] = cur.rowcount
            conn.commit()
            logger.info("Purged %d old analyses before %s", stats["analyses_purged"], cutoff_timestamp)
    except Exception as exc:
        logger.error("Error purging old database records: %s", exc)
        stats["error"] = str(exc)
    finally:
        conn.close()

    return stats


def cleanup_temporary_upload(file_uuid: Optional[str] = None, file_path: Optional[str] = None) -> int:
    """
    Deletes temporary uploaded resume files after analysis finishes or fails (#500).
    Removes files on both success and error execution paths to protect student privacy.
    Returns the count of files successfully removed.
    """
    removed_count = 0
    if file_path:
        p = Path(file_path)
        if p.exists() and p.is_file():
            try:
                p.unlink()
                removed_count += 1
                logger.info("Cleaned up temporary upload file: %s", file_path)
            except Exception as exc:
                logger.warning("Could not remove temporary file %s: %s", file_path, exc)

    if file_uuid:
        upload_dir = Path(config.UPLOAD_FOLDER)
        if upload_dir.exists():
            prefix = str(file_uuid)
            for item in upload_dir.iterdir():
                if item.is_file() and (item.name.startswith(f"{prefix}_") or item.name.startswith(f"{prefix}.")):
                    try:
                        item.unlink()
                        removed_count += 1
                        logger.info("Cleaned up temporary upload file matching UUID %s: %s", file_uuid, item)
                    except Exception as exc:
                        logger.warning("Could not remove temporary upload file %s: %s", item, exc)

    return removed_count


def run_full_retention_policy(
    max_file_age_hours: Optional[int] = None,
    max_db_age_days: int = 30,
    dry_run: bool = False,
    *,
    max_file_age_days: Optional[int] = None,
    reference_time: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Executes a comprehensive data retention pass across both local artifacts and database entries.
    Defaults to `config.FILE_RETENTION_DAYS` for upload and report files when no explicit window is given.
    """
    file_stats = cleanup_expired_files(
        max_age_hours=max_file_age_hours,
        max_age_days=max_file_age_days,
        dry_run=dry_run,
        reference_time=reference_time,
    )
    db_stats = cleanup_database_records(
        max_age_days=max_db_age_days,
        dry_run=dry_run,
        reference_time=reference_time,
    )
    return {
        "files": file_stats,
        "database": db_stats,
        "dry_run": dry_run,
    }


if __name__ == "__main__":
    from utils.logger_config import configure_logging

    configure_logging()
    retention_days = int(getattr(config, "FILE_RETENTION_DAYS", 7))
    logger.info("Executing automated upload and report file cleanup (retention=%d days)...", retention_days)
    results = cleanup_old_files(retention_days=retention_days)
    logger.info(
        "Cleanup finished: %d files removed, %d bytes reclaimed.",
        results["files_removed"],
        results["bytes_reclaimed"],
    )
