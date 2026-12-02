import pytest

from app.core import crypto


def test_encrypt_decrypt_round_trip() -> None:
    sealed = crypto.encrypt("hello@example.com")
    assert sealed.startswith("enc:v1:test:")
    assert crypto.decrypt(sealed) == "hello@example.com"


def test_decrypt_passes_through_plaintext_values() -> None:
    # Data the encryption migration hasn't reached yet, or never encrypted in the first place.
    assert crypto.decrypt("not-encrypted") == "not-encrypted"


def test_email_index_ignores_case_and_whitespace() -> None:
    assert crypto.email_index(" Person@Example.com ") == crypto.email_index("person@example.com")


def test_check_configuration_raises_when_keys_are_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENCRYPTION_KEYS", "")
    monkeypatch.setenv("EMAIL_INDEX_KEY", "")
    crypto.reset_cache()
    try:
        with pytest.raises(crypto.EncryptionError):
            crypto.check_configuration()
    finally:
        monkeypatch.undo()
        crypto.reset_cache()
