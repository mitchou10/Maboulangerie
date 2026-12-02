from pydantic_settings import BaseSettings, SettingsConfigDict


class EncryptionSettings(BaseSettings):
    """Encryption at rest of people's emails. No default: a key known by everyone would protect
    nothing."""

    # "key_id:key,key_id:key"; each key is 32 bytes in base64 (`openssl rand -base64 32`). The
    # **first** one encrypts; the following ones are only read back, for the time of a rotation.
    ENCRYPTION_KEYS: str = ""
    # Key of the email fingerprint (same 32-byte format, no key_id), distinct from the ones above.
    EMAIL_INDEX_KEY: str = ""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )
