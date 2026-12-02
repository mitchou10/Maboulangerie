"""Application-level encryption (AES-256-GCM) of personal data: the key never travels through SQL
queries.

An encrypted value is written as ``enc:v1:<key id>:<base64(nonce + ciphertext)>``. A value without
this prefix is returned as-is: data the encryption migration hasn't reached yet.
"""

import base64
import binascii
import hashlib
import hmac
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import EncryptionSettings

PREFIX = "enc:v1:"
KEY_BYTES = 32
NONCE_BYTES = 12


class EncryptionError(RuntimeError):
    """Missing or invalid configuration, or a value unreadable with the keys provided."""


def _decode_key(value: str, label: str) -> bytes:
    try:
        key = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError) as error:
        raise EncryptionError(f"{label}: the key is not base64") from error
    if len(key) != KEY_BYTES:
        raise EncryptionError(f"{label}: the key must be {KEY_BYTES} bytes") from None
    return key


@lru_cache
def _keys() -> tuple[str, dict[str, bytes]]:
    """(active key id, keys by id)."""
    entries = [entry for entry in EncryptionSettings().ENCRYPTION_KEYS.split(",") if entry.strip()]
    if not entries:
        raise EncryptionError("ENCRYPTION_KEYS is not set")
    keys: dict[str, bytes] = {}
    for entry in entries:
        key_id, separator, value = entry.strip().partition(":")
        if not separator or not key_id or key_id in keys:
            raise EncryptionError("ENCRYPTION_KEYS: expected format 'id:key', distinct ids")
        keys[key_id] = _decode_key(value, f"ENCRYPTION_KEYS ({key_id})")
    return next(iter(keys)), keys


@lru_cache
def _index_key() -> bytes:
    value = EncryptionSettings().EMAIL_INDEX_KEY
    if not value:
        raise EncryptionError("EMAIL_INDEX_KEY is not set")
    return _decode_key(value, "EMAIL_INDEX_KEY")


def check_configuration() -> None:
    """At startup: better to refuse to start than fail on the first connection."""
    _keys()
    _index_key()


def reset_cache() -> None:
    """Re-read the keys (rotation, tests)."""
    _keys.cache_clear()
    _index_key.cache_clear()


def is_current(value: str) -> bool:
    return value.startswith(f"{PREFIX}{_keys()[0]}:")


def encrypt(value: str) -> str:
    key_id, keys = _keys()
    nonce = os.urandom(NONCE_BYTES)
    sealed = AESGCM(keys[key_id]).encrypt(nonce, value.encode(), key_id.encode())
    return f"{PREFIX}{key_id}:{base64.b64encode(nonce + sealed).decode()}"


def decrypt(value: str) -> str:
    if not value.startswith(PREFIX):
        return value
    key_id, _, payload = value.removeprefix(PREFIX).partition(":")
    key = _keys()[1].get(key_id)
    if key is None:
        raise EncryptionError(f"No key '{key_id}' in ENCRYPTION_KEYS")
    try:
        raw = base64.b64decode(payload, validate=True)
        return AESGCM(key).decrypt(raw[:NONCE_BYTES], raw[NONCE_BYTES:], key_id.encode()).decode()
    except (InvalidTag, binascii.Error, ValueError) as error:
        raise EncryptionError(f"Value unreadable with key '{key_id}'") from error


def email_index(email: str) -> str:
    """Fingerprint of an address (case and whitespace ignored): find it exactly without
    decrypting it."""
    return hmac.new(_index_key(), email.strip().lower().encode(), hashlib.sha256).hexdigest()
