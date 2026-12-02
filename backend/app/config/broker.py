from pydantic_settings import BaseSettings, SettingsConfigDict


class SimpleBrokerSettings(BaseSettings):
    # Where the queues of the "simple" services live. The scheme picks the broker: `amqp://` is
    # RabbitMQ; others can be added in app.core.task_dispatch. Empty: simple services can't be
    # given tasks (the task is marked failed, 503).
    SIMPLE_BROKER_URL: str = ""

    model_config = SettingsConfigDict(
        case_sensitive=True, env_file=(".env", ".env.local"), extra="ignore"
    )
