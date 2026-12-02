from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    DATABASE_URL: str = (
        "postgresql+asyncpg://maboulangerie:maboulangerie@localhost:5432/maboulangerie"
    )

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )
