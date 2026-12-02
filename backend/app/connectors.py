import redis

from app.config import RedisSettings
from app.schemas.health import DependencyStatus


class RedisConnector:
    def __init__(self, url: str) -> None:
        self.client = redis.Redis.from_url(url, decode_responses=True)

    def get_health(self) -> DependencyStatus:
        try:
            self.client.ping()
            return DependencyStatus(name="redis", status="healthy")
        except redis.RedisError as error:
            return DependencyStatus(name="redis", status="unhealthy", extras={"error": str(error)})


redis_settings = RedisSettings()
redis_connector = RedisConnector(redis_settings.REDIS_URL)
