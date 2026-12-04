"""
Consent and Processing Receipts Subsystem (utils/consent_receipt_generator.py)
==============================================================================
Generates auditable, downloadable processing receipts for AI analyses detailing
timestamp, selected privacy preferences, AI provider and model version, input files
processed, data retention policy, and cryptographic verification hash (Issue #825).
"""

from datetime import datetime, timezone
import hashlib
import json
import uuid
from typing import Dict, Any, List, Optional


def generate_processing_receipt(
    student_id: str,
    action_type: str,
    privacy_options: Optional[Dict[str, Any]] = None,
    ai_provider: Optional[str] = "Google Gemini",
    model_name: Optional[str] = "gemini-1.5-flash",
    files_processed: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Generates a structured processing receipt with a cryptographic hash.
    """
    receipt_id = f"rcpt_{uuid.uuid4().hex[:12]}"
    now_utc = datetime.now(timezone.utc).isoformat()
    opts = privacy_options or {
        "allow_recruiter_sharing": False,
        "anonymize_pii": True,
        "retention_days": 30,
        "allow_ai_training": False,
    }
    files = files_processed or [{"filename": "resume.pdf", "file_type": "application/pdf", "size_bytes": 104200}]

    payload_for_hashing = {
        "receipt_id": receipt_id,
        "student_id": student_id,
        "action_type": action_type,
        "processed_at": now_utc,
        "ai_provider": ai_provider,
        "model_name": model_name,
        "privacy_options": opts,
        "files_processed": files,
    }

    raw_bytes = json.dumps(payload_for_hashing, sort_keys=True).encode("utf-8")
    verification_hash = hashlib.sha256(raw_bytes).hexdigest()

    receipt = {
        "receipt_id": receipt_id,
        "verification_hash": verification_hash,
        "student_id": student_id,
        "action_type": action_type,
        "timestamp_utc": now_utc,
        "ai_processing_details": {
            "provider": ai_provider,
            "model_name": model_name,
            "stateless_processing": True,
            "zero_training_guarantee": not opts.get("allow_ai_training", False),
        },
        "privacy_and_consent": opts,
        "files_processed": files,
        "download_filename": f"processing_receipt_{receipt_id}.json",
    }

    return {
        "success": True,
        "receipt": receipt,
    }
