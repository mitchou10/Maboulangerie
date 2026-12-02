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


class MemberAdd(BaseModel):
    email: EmailStr
    role: GroupRole = GroupRole.MEMBER


class MemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: GroupRole
    created_at: datetime
