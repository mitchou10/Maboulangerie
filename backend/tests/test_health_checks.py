from unittest.mock import MagicMock

from app.connectors import RedisConnector
from app.core.security.keycloak_client import get_keycloak_health


def test_redis_connector_reports_healthy_when_reachable() -> None:
    connector = RedisConnector("redis://localhost:6379/0")
    connector.client = MagicMock(ping=MagicMock(return_value=True))

    status = connector.get_health()

    assert status.name == "redis"
    assert status.status == "healthy"
    assert status.extras == {}


def test_redis_connector_reports_unhealthy_when_unreachable() -> None:
    # No Redis listens on this port: ping() raises redis.ConnectionError (a redis.RedisError).
    connector = RedisConnector("redis://localhost:1/0")

    status = connector.get_health()

    assert status.name == "redis"
    assert status.status == "unhealthy"
    assert "error" in status.extras


def test_keycloak_health_reports_unhealthy_when_unreachable(monkeypatch) -> None:
    import app.core.security.keycloak_client as keycloak_client_module

    def raise_connection_error():
        raise ConnectionError("Connection refused")

    monkeypatch.setattr(
        keycloak_client_module.keycloak_openid, "well_known", raise_connection_error
    )

    status = get_keycloak_health()

    assert status.name == "keycloak"
    assert status.status == "unhealthy"
    assert status.extras == {"error": "Connection refused"}
