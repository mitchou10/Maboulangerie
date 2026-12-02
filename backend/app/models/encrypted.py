"""Encrypted column types: encryption and decryption happen here, the rest of the code reads
plaintext.

An encrypted column **cannot be searched, sorted, or compared in SQL** (two encryptions of the
same value differ): do it in Python, or with a fingerprint (`app.core.crypto.email_index`).
"""

import json

from sqlalchemy import String
from sqlalchemy.types import TypeDecorator

from app.core.crypto import decrypt, encrypt


class EncryptedString(TypeDecorator):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect) -> str | None:
        return encrypt(value) if value else value

    def process_result_value(self, value: str | None, dialect) -> str | None:
        return decrypt(value) if value else value


class EncryptedJSON(TypeDecorator):
    """Any JSON value, encrypted as a whole. NULL stays NULL; everything else (even `{}`) is
    sealed, so the shape of the data doesn't leak either."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect) -> str | None:
        return None if value is None else encrypt(json.dumps(value))

    def process_result_value(self, value: str | None, dialect):
        return None if value is None else json.loads(decrypt(value))
