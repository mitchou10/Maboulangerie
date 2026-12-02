from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisSettings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379/0"
    # Where the workers' queues live: the backend only sends them a task id (see
    # app.core.task_dispatch), never the data of the task.
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )
