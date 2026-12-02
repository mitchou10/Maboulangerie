from typing import Literal

from pydantic import BaseModel


class DependencyStatus(BaseModel):
    name: str
    status: Literal["healthy", "unhealthy"]
    extras: dict[str, str] = {}


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    dependencies: list[DependencyStatus]
