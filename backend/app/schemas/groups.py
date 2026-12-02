from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.group import GroupRole


class GroupCreate(BaseModel):
    name: str
    description: str = ""


class GroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    rate_limit: int | None
    created_at: datetime


class MyGroupRead(BaseModel):
    """A group as seen by one of its own members: same fields as `GroupRead`, plus their role."""

    id: UUID
    name: str
    description: str
    role: GroupRole
    # The caller's own limit within the group, and the one shared by the whole group.
    rate_limit: int | None
    group_rate_limit: int | None


class MemberAdd(BaseModel):
    email: EmailStr
    role: GroupRole = GroupRole.MEMBER


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: GroupRole
    rate_limit: int | None
    created_at: datetime


class RateLimitUpdate(BaseModel):
    """Requests allowed per minute; `null` removes the limit."""

    rate_limit: int | None = Field(ge=1)
