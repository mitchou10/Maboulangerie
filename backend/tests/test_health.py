from importlib.metadata import version

from fastapi.testclient import TestClient

from app.main import app
from app.routers.health import check_keycloak, check_redis
from app.schemas.health import DependencyStatus

client = TestClient(app)


def test_health_reports_ok_when_all_dependencies_are_healthy() -> None:
    app.dependency_overrides[check_redis] = lambda: DependencyStatus(name="redis", status="healthy")
    app.dependency_overrides[check_keycloak] = lambda: DependencyStatus(
        name="keycloak", status="healthy"
    )
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": version("app-backend"),
        "dependencies": [
            {"name": "redis", "status": "healthy", "extras": {}},
            {"name": "keycloak", "status": "healthy", "extras": {}},
        ],
    }


def test_health_reports_degraded_when_a_dependency_is_unhealthy() -> None:
    app.dependency_overrides[check_redis] = lambda: DependencyStatus(
        name="redis", status="unhealthy", extras={"error": "connection refused"}
    )
    app.dependency_overrides[check_keycloak] = lambda: DependencyStatus(
        name="keycloak", status="healthy"
    )
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "degraded"
    assert body["dependencies"][0] == {
        "name": "redis",
        "status": "unhealthy",
        "extras": {"error": "connection refused"},
    }
