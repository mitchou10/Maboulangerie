from pydantic_settings import BaseSettings, SettingsConfigDict


class TlsSettings(BaseSettings):
    """Verification of TLS certificates for the backend's outgoing calls (Keycloak, future
    external APIs). Enabled by default. `SSL_CA_BUNDLE` (a PEM file path) adds an internal CA;
    `SSL_VERIFY=false` disables verification - for troubleshooting only, never in production."""

    SSL_VERIFY: bool = True
    SSL_CA_BUNDLE: str = ""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )

    @property
    def verify(self) -> bool | str:
        """Value of the `verify` parameter expected by httpx and python-keycloak: `False`, a CA
        path, or `True`."""
        if not self.SSL_VERIFY:
            return False
        return self.SSL_CA_BUNDLE or True
