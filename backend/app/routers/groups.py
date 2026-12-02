"""Group management: creating groups and adding/removing/listing their members.

Only a platform admin (Keycloak ``admin``/``realm-admin`` role) can create a group. Managing a
group's membership is open to the platform admin too, but also to any of that group's own members
who hold ``GroupRole.ADMIN`` - a group admin can add someone to their group with whatever role
they choose, without needing the platform-wide admin role.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import decrypt, email_index, encrypt
from app.core.security.factory import RequestContext, get_current_user
from app.db import get_db
from app.models.group import Group, GroupRole, UserGroup
from app.schemas.groups import GroupCreate, GroupRead, MemberAdd, MemberRead, MyGroupRead

router = APIRouter(prefix="/groups", tags=["Groups"])

CurrentUser = Annotated[RequestContext, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _require_group_manager(group_id: UUID, user: RequestContext, db: AsyncSession) -> None:
    """Platform admin, or a member of this specific group with role=admin."""
    if user.is_admin:
        return
    stmt = select(UserGroup.id).where(
        UserGroup.group_id == group_id,
        UserGroup.email_index == email_index(user.email),
        UserGroup.role == GroupRole.ADMIN,
    )
    result = await db.execute(stmt)
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin or this group's own admin can manage its members",
        )


async def _get_group_or_404(group_id: UUID, db: AsyncSession) -> Group:
    group = await db.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    return group


@router.post("", response_model=GroupRead, status_code=status.HTTP_201_CREATED)
async def create_group(payload: GroupCreate, user: CurrentUser, db: DbSession) -> Group:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only a platform admin can create groups"
        )
    group = Group(name=payload.name, description=payload.description)
    db.add(group)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A group with this name already exists"
        ) from error
    await db.refresh(group)
    return group


@router.get("", response_model=list[GroupRead])
async def list_groups(user: CurrentUser, db: DbSession) -> list[Group]:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only a platform admin can list groups"
        )
    result = await db.execute(select(Group).order_by(Group.name))
    return list(result.scalars().all())


@router.get("/mine", response_model=list[MyGroupRead])
async def list_my_groups(user: CurrentUser, db: DbSession) -> list[MyGroupRead]:
    """Groups the caller belongs to, with their role in each - the sidebar's "Groupes" view."""
    stmt = (
        select(Group.id, Group.name, Group.description, UserGroup.role)
        .join(UserGroup, UserGroup.group_id == Group.id)
        .where(UserGroup.email_index == email_index(user.email))
        .order_by(Group.name)
    )
    rows = (await db.execute(stmt)).all()
    return [
        MyGroupRead(id=row.id, name=row.name, description=row.description, role=row.role)
        for row in rows
    ]


@router.get("/{group_id}/members", response_model=list[MemberRead])
async def list_members(group_id: UUID, user: CurrentUser, db: DbSession) -> list[MemberRead]:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    result = await db.execute(
        select(UserGroup).where(UserGroup.group_id == group_id).order_by(UserGroup.created_at)
    )
    return [
        MemberRead(
            id=member.id,
            email=decrypt(member.email),
            role=member.role,
            created_at=member.created_at,
        )
        for member in result.scalars().all()
    ]


@router.post("/{group_id}/members", response_model=MemberRead, status_code=status.HTTP_201_CREATED)
async def add_member(
    group_id: UUID, payload: MemberAdd, user: CurrentUser, db: DbSession
) -> MemberRead:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    member = UserGroup(
        group_id=group_id,
        email=encrypt(payload.email),
        email_index=email_index(payload.email),
        role=payload.role,
    )
    db.add(member)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already a member of the group",
        ) from error
    await db.refresh(member)
    return MemberRead(
        id=member.id, email=payload.email, role=member.role, created_at=member.created_at
    )


@router.delete("/{group_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(group_id: UUID, member_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    member = await db.get(UserGroup, member_id)
    if member is None or member.group_id != group_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    await db.delete(member)
    await db.commit()
