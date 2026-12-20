"""Hash-chain verification for administrative audit logs."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List


def compute_entry_hash(entry: Dict[str, Any], prev_hash: str) -> str:
    payload = json.dumps({"prev_hash": prev_hash, "entry": entry}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_audit_chain(chain: List[Dict[str, Any]]) -> bool:
    """Verify that each record's hash matches the previous record's hash."""
    prev_hash = "0" * 64
    for record in chain:
        expected = compute_entry_hash(record["entry"], prev_hash)
        if record.get("hash") != expected or record.get("prev_hash") != prev_hash:
            return False
        prev_hash = expected
    return True
