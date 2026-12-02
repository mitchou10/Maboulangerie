"""Encrypted column types: encryption and decryption happen here, the rest of the code reads
plaintext.

An encrypted column **cannot be searched, sorted, or compared in SQL** (two encryptions of the
same value differ): do it in Python, or with a fingerprint (`app.core.crypto.email_index`).
"""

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
