from importlib.metadata import PackageNotFoundError, version
from typing import Annotated

from fastapi import APIRouter, Depends

from app.connectors import redis_connector
from app.core.security.keycloak_client import get_keycloak_health
from app.schemas.health import DependencyStatus, Health

router = APIRouter(tags=["Health"])


def check_redis() -> DependencyStatus:
    return redis_connector.get_health()


def check_keycloak() -> DependencyStatus:
    return get_keycloak_health()


def _app_version() -> str:
    """The version hatchling read from pyproject.toml's `[project] version` at build/install
    time - not duplicated anywhere, and bumped automatically by release-please."""
    try:
        return version("app-backend")
    except PackageNotFoundError:
        return "0.0.0-dev"


@router.get("/health", summary="Liveness and dependency check", response_model=Health)
def health(
    redis_status: Annotated[DependencyStatus, Depends(check_redis)],
    keycloak_status: Annotated[DependencyStatus, Depends(check_keycloak)],
) -> Health:
    dependencies = [redis_status, keycloak_status]
    overall = (
        "ok" if all(dependency.status == "healthy" for dependency in dependencies) else "degraded"
    )
    return Health(status=overall, version=_app_version(), dependencies=dependencies)
