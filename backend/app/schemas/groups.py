from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr

from app.models.group import GroupRole


class GroupCreate(BaseModel):
    name: str
    description: str = ""


class GroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    created_at: datetime


class MyGroupRead(BaseModel):
    """A group as seen by one of its own members: same fields as `GroupRead`, plus their role."""

    id: UUID
    name: str
    description: str
    role: GroupRole


class MemberAdd(BaseModel):
    email: EmailStr
    role: GroupRole = GroupRole.MEMBER


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: GroupRole
    created_at: datetime
