"""
Database Connection Leak Detector (utils/db_connection_leak_detector.py)
=========================================================================
Development helper that tracks open database connections by caller location
(route or background task) and emits a warning if a connection is not released
before the request/task finishes—without exposing private database content (#1270).
"""

import threading
import traceback
from typing import Any, Dict, List


class ConnectionLeakTracker:
    """Tracks acquired vs released DB connections for leak detection in development."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._open_connections: Dict[int, Dict[str, str]] = {}

    def register_acquire(self, conn: Any, source: str = "") -> int:
        conn_id = id(conn)
        caller = source or self._capture_caller()
        with self._lock:
            self._open_connections[conn_id] = {"caller": caller}
        return conn_id

    def register_release(self, conn: Any) -> None:
        conn_id = id(conn)
        with self._lock:
            self._open_connections.pop(conn_id, None)

    def detect_leaks(self) -> List[Dict[str, str]]:
        with self._lock:
            return [
                {
                    "connection_id": str(cid),
                    "caller": info["caller"],
                    "warning": f"Database connection acquired at '{info['caller']}' was not released.",
                }
                for cid, info in self._open_connections.items()
            ]

    def reset(self) -> None:
        with self._lock:
            self._open_connections.clear()

    @staticmethod
    def _capture_caller() -> str:
        stack = traceback.extract_stack(limit=4)
        if len(stack) >= 2:
            frame = stack[-2]
            return f"{frame.filename}:{frame.lineno} ({frame.name})"
        return "unknown"
