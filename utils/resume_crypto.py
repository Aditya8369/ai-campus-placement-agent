"""
Resume Text Encryption & Key Management Service (#922)
======================================================
Provides transparent encryption and decryption for stored resume text at rest.
Supports key rotation, multi-key decryption, and fail-safe plaintext fallback.

Key Features & Guarantees:
1. Optional & Off by Default:
   - Enabled via environment variable: RESUME_ENCRYPTION_ENABLED=true (or RESUME_TEXT_ENCRYPTION_KEY).
   - Off by default for existing installs (returns plain text untouched when disabled).
2. Encryption Key Material:
   - Configured via RESUME_TEXT_ENCRYPTION_KEY (URL-safe base64-encoded 32-byte Fernet key,
     or a passphrase/secret string that will be deterministically derived into a Fernet key).
3. Multi-Key Decryption & Key Rotation Support:
   - Supports key rotation via RESUME_TEXT_FALLBACK_KEYS (comma-separated list of previous keys).
   - Attempts decryption with the primary key first, then gracefully tries fallback keys in order.
   - If a record is not encrypted (e.g. created before encryption was enabled), it returns the plaintext safely.
4. Identifiable Ciphertext Prefix:
   - Encrypted strings are prefixed with 'enc::v1::' to cleanly distinguish ciphertext from unencrypted plaintext.
"""

from __future__ import annotations

import base64
import hashlib
import logging
import os
from typing import Any, List, Optional

logger = logging.getLogger(__name__)

CIPHERTEXT_PREFIX = "enc::v1::"


def _derive_fernet_key(key_str: str) -> bytes:
    """
    Ensures the given string is converted to a valid 32-byte URL-safe base64-encoded Fernet key.
    If the string is already a valid 32-byte base64 string, it is used directly.
    Otherwise, SHA-256 is used to derive a consistent 32-byte key and base64-encoded.
    """
    clean = key_str.strip()
    try:
        decoded = base64.urlsafe_b64decode(clean)
        if len(decoded) == 32:
            return clean.encode("utf-8")
    except Exception:
        pass

    # Deterministically derive 32-byte key using SHA-256
    derived_bytes = hashlib.sha256(clean.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(derived_bytes)


class ResumeCryptoService:
    """Handles encryption and decryption of resume text at rest."""

    def __init__(self):
        self._primary_fernet = None
        self._fallback_fernets: List[Any] = []
        self._initialized = False

    def _get_fernet_instances(self):
        """Lazy-loads and caches Fernet instances based on current config."""
        from cryptography.fernet import Fernet
        import config

        primary_key = (
            getattr(config, "RESUME_TEXT_ENCRYPTION_KEY", None)
            or os.getenv("RESUME_TEXT_ENCRYPTION_KEY", "")
        ).strip()

        if not primary_key:
            return None, []

        try:
            p_key_bytes = _derive_fernet_key(primary_key)
            primary_fernet = Fernet(p_key_bytes)
        except Exception as e:
            logger.error(f"Failed to initialize primary resume encryption key: {e}")
            primary_fernet = None

        fallback_keys_raw = (
            getattr(config, "RESUME_TEXT_FALLBACK_KEYS", None)
            or os.getenv("RESUME_TEXT_FALLBACK_KEYS", "")
        ).strip()

        fallback_fernets = []
        if fallback_keys_raw:
            for k in fallback_keys_raw.split(","):
                k_clean = k.strip()
                if not k_clean or k_clean == primary_key:
                    continue
                try:
                    f_bytes = _derive_fernet_key(k_clean)
                    fallback_fernets.append(Fernet(f_bytes))
                except Exception as fe:
                    logger.warning(f"Skipping invalid fallback encryption key: {fe}")

        return primary_fernet, fallback_fernets

    def is_encryption_enabled(self) -> bool:
        """
        Returns True if encryption is explicitly enabled or if an encryption key is configured.
        Off by default.
        """
        import config
        enabled_flag = getattr(config, "RESUME_ENCRYPTION_ENABLED", None)
        if enabled_flag is None:
            enabled_flag = os.getenv("RESUME_ENCRYPTION_ENABLED", "false").lower() in ("true", "1", "yes")

        key = (
            getattr(config, "RESUME_TEXT_ENCRYPTION_KEY", None)
            or os.getenv("RESUME_TEXT_ENCRYPTION_KEY", "")
        ).strip()

        return bool(enabled_flag or key)

    def encrypt_text(self, plaintext: Optional[str]) -> Optional[str]:
        """
        Encrypts plaintext if encryption is enabled.
        Returns ciphertext prefixed with 'enc::v1::'.
        If encryption is disabled or text is None/empty, returns original text.
        """
        if not plaintext or not isinstance(plaintext, str):
            return plaintext

        if not self.is_encryption_enabled():
            return plaintext

        # Already encrypted?
        if plaintext.startswith(CIPHERTEXT_PREFIX):
            return plaintext

        try:
            primary_fernet, _ = self._get_fernet_instances()
            if not primary_fernet:
                return plaintext

            token = primary_fernet.encrypt(plaintext.encode("utf-8"))
            return f"{CIPHERTEXT_PREFIX}{token.decode('utf-8')}"
        except Exception as e:
            logger.error(f"Error encrypting resume text: {e}")
            return plaintext

    def decrypt_text(self, ciphertext: Optional[str]) -> Optional[str]:
        """
        Decrypts ciphertext if it is prefixed with 'enc::v1::'.
        Tries primary key first, then fallback keys in order.
        If plaintext is unencrypted or decryption fails on non-encrypted text, returns it safely.
        """
        if not ciphertext or not isinstance(ciphertext, str):
            return ciphertext

        if not ciphertext.startswith(CIPHERTEXT_PREFIX):
            # Text was stored unencrypted (e.g. before encryption was turned on)
            return ciphertext

        raw_token = ciphertext[len(CIPHERTEXT_PREFIX):].strip()
        token_bytes = raw_token.encode("utf-8")

        primary_fernet, fallback_fernets = self._get_fernet_instances()

        # Try primary key
        if primary_fernet:
            try:
                decrypted_bytes = primary_fernet.decrypt(token_bytes)
                return decrypted_bytes.decode("utf-8")
            except Exception:
                pass

        # Try fallback keys for key rotation
        for fallback_fernet in fallback_fernets:
            try:
                decrypted_bytes = fallback_fernet.decrypt(token_bytes)
                return decrypted_bytes.decode("utf-8")
            except Exception:
                continue

        logger.error("Failed to decrypt resume text with primary and fallback keys.")
        return ciphertext

    def rotate_text(self, ciphertext: Optional[str]) -> Optional[str]:
        """
        Re-encrypts a stored ciphertext using the current primary key.
        Useful during key rotation migrations.
        """
        if not ciphertext or not isinstance(ciphertext, str):
            return ciphertext

        decrypted = self.decrypt_text(ciphertext)
        if decrypted == ciphertext and ciphertext.startswith(CIPHERTEXT_PREFIX):
            # Failed to decrypt
            return ciphertext

        return self.encrypt_text(decrypted)


# Global singleton instance
resume_crypto = ResumeCryptoService()
