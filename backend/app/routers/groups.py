"""Group management: creating groups and adding/removing/listing their members.

Only a platform admin (Keycloak ``admin``/``realm-admin`` role) can create a group. Managing a
group's membership is open to the platform admin too, but also to any of that group's own members
who hold ``GroupRole.ADMIN`` - a group admin can add someone to their group with whatever role
they choose, without needing the platform-wide admin role.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.client_keys import create_client_key
from app.core.crypto import decrypt, email_index, encrypt
from app.core.pagination import Page, PaginationDep, paginate
from app.core.rate_limit import enforce_group_rate_limits
from app.core.registry import now
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_stats import service_stats_statement, status_of
from app.db import get_db
from app.models.group import Group, GroupRole, UserGroup
from app.models.service import ApiKey, GroupService, Service
from app.schemas.groups import (
    GroupCreate,
    GroupRead,
    MemberAdd,
    MemberRead,
    MyGroupRead,
    RateLimitUpdate,
)
from app.schemas.services import ApiKeyCreate, ApiKeyCreated, ApiKeyRead, ServiceAccessRead

router = APIRouter(
    prefix="/groups", tags=["Groups"], dependencies=[Depends(enforce_group_rate_limits)]
)

CurrentUser = Annotated[RequestContext, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


def _require_session(user: RequestContext) -> None:
    if user.via_api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="API keys can't manage API keys"
        )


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


async def _require_group_member(group_id: UUID, user: RequestContext, db: AsyncSession) -> None:
    """Platform admin, or any member of this specific group."""
    if user.is_admin:
        return
    stmt = select(UserGroup.id).where(
        UserGroup.group_id == group_id, UserGroup.email_index == email_index(user.email)
    )
    if (await db.execute(stmt)).scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only a member of this group can see this"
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


@router.get("", response_model=Page[GroupRead])
async def list_groups(user: CurrentUser, db: DbSession, page: PaginationDep) -> Page[GroupRead]:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Only a platform admin can list groups"
        )
    groups, total = await paginate(
        db, select(Group).order_by(Group.name, Group.id), page, scalars=True
    )
    return Page[GroupRead](items=groups, total=total, limit=page.limit, offset=page.offset)


@router.get("/mine", response_model=Page[MyGroupRead])
async def list_my_groups(
    user: CurrentUser, db: DbSession, page: PaginationDep
) -> Page[MyGroupRead]:
    """Groups the caller belongs to, with their role in each - the sidebar's "Groupes" view."""
    stmt = (
        select(
            Group.id,
            Group.name,
            Group.description,
            UserGroup.role,
            UserGroup.rate_limit,
            Group.rate_limit.label("group_rate_limit"),
        )
        .join(UserGroup, UserGroup.group_id == Group.id)
        .where(UserGroup.email_index == email_index(user.email))
        .order_by(Group.name, Group.id)
    )
    rows, total = await paginate(db, stmt, page)
    items = [
        MyGroupRead(
            id=row.id,
            name=row.name,
            description=row.description,
            role=row.role,
            rate_limit=row.rate_limit,
            group_rate_limit=row.group_rate_limit,
        )
        for row in rows
    ]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


def _member_read(member: UserGroup, email: str) -> MemberRead:
    return MemberRead(
        id=member.id,
        email=email,
        role=member.role,
        rate_limit=member.rate_limit,
        created_at=member.created_at,
    )


@router.get("/{group_id}/members", response_model=Page[MemberRead])
async def list_members(
    group_id: UUID, user: CurrentUser, db: DbSession, page: PaginationDep
) -> Page[MemberRead]:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    members, total = await paginate(
        db,
        select(UserGroup)
        .where(UserGroup.group_id == group_id)
        .order_by(UserGroup.created_at, UserGroup.id),
        page,
        scalars=True,
    )
    return Page(
        items=[_member_read(member, decrypt(member.email)) for member in members],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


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
    return _member_read(member, payload.email)


@router.delete("/{group_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(group_id: UUID, member_id: UUID, user: CurrentUser, db: DbSession) -> None:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    member = await db.get(UserGroup, member_id)
    if member is None or member.group_id != group_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    await db.delete(member)
    await db.commit()


@router.patch("/{group_id}/rate-limit", response_model=GroupRead)
async def set_group_rate_limit(
    group_id: UUID, payload: RateLimitUpdate, user: CurrentUser, db: DbSession
) -> Group:
    """Requests per minute shared by the whole group (`null` = unlimited). Platform admin only."""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin can set a group's rate limit",
        )
    group = await _get_group_or_404(group_id, db)
    group.rate_limit = payload.rate_limit
    await db.commit()
    await db.refresh(group)
    return group


@router.patch("/{group_id}/members/{member_id}/rate-limit", response_model=MemberRead)
async def set_member_rate_limit(
    group_id: UUID, member_id: UUID, payload: RateLimitUpdate, user: CurrentUser, db: DbSession
) -> MemberRead:
    """Requests per minute for one member (`null` = none of their own). The group's limit, shared
    by all its members, still applies on top."""
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    member = await db.get(UserGroup, member_id)
    if member is None or member.group_id != group_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found")
    member.rate_limit = payload.rate_limit
    await db.commit()
    await db.refresh(member)
    return _member_read(member, decrypt(member.email))


@router.get("/{group_id}/services", response_model=Page[ServiceAccessRead])
async def list_group_services(
    group_id: UUID, user: CurrentUser, db: DbSession, page: PaginationDep
) -> Page[ServiceAccessRead]:
    """The services the members of this group may use."""
    await _get_group_or_404(group_id, db)
    await _require_group_member(group_id, user, db)
    stmt = (
        service_stats_statement()
        .join(GroupService, GroupService.service_id == Service.id)
        .where(GroupService.group_id == group_id)
        .order_by(Service.name, Service.id)
    )
    rows, total = await paginate(db, stmt, page)
    items = [
        ServiceAccessRead(
            id=row.Service.id,
            name=row.Service.name,
            description=row.Service.description,
            type=row.Service.type,
            status=status_of(row),
        )
        for row in rows
    ]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


def _require_platform_admin(user: RequestContext) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin can link a group to a service",
        )


@router.put("/{group_id}/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def grant_service(group_id: UUID, service_id: UUID, user: CurrentUser, db: DbSession) -> None:
    """Gives the group's members access to the service. Idempotent."""
    _require_platform_admin(user)
    await _get_group_or_404(group_id, db)
    if await db.get(Service, service_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    await db.execute(
        insert(GroupService)
        .values(group_id=group_id, service_id=service_id)
        .on_conflict_do_nothing(constraint="ux_group_services")
    )
    await db.commit()


@router.delete("/{group_id}/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_service(
    group_id: UUID, service_id: UUID, user: CurrentUser, db: DbSession
) -> None:
    _require_platform_admin(user)
    await _get_group_or_404(group_id, db)
    await db.execute(
        delete(GroupService).where(
            GroupService.group_id == group_id, GroupService.service_id == service_id
        )
    )
    await db.commit()


# A group's keys: its service account. The group's admin (or a platform admin) manages them.


@router.post(
    "/{group_id}/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED
)
async def create_group_key(
    group_id: UUID, payload: ApiKeyCreate, user: CurrentUser, db: DbSession
) -> ApiKeyCreated:
    """A key for the group's service account: it reaches the group's services and draws on the
    group's rate limit. The full key is in this answer only."""
    _require_session(user)
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    record, key = await create_client_key(
        db, label=payload.label, expires_in_seconds=payload.expires_in_seconds, group_id=group_id
    )
    return ApiKeyCreated(**ApiKeyRead.model_validate(record).model_dump(), key=key)


@router.get("/{group_id}/api-keys", response_model=Page[ApiKeyRead])
async def list_group_keys(
    group_id: UUID, user: CurrentUser, db: DbSession, page: PaginationDep
) -> Page[ApiKeyRead]:
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    keys, total = await paginate(
        db,
        select(ApiKey)
        .where(ApiKey.group_id == group_id)
        .order_by(ApiKey.created_at.desc(), ApiKey.id),
        page,
        scalars=True,
    )
    return Page[ApiKeyRead](items=keys, total=total, limit=page.limit, offset=page.offset)


@router.delete("/{group_id}/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_group_key(group_id: UUID, key_id: UUID, user: CurrentUser, db: DbSession) -> None:
    _require_session(user)
    await _get_group_or_404(group_id, db)
    await _require_group_manager(group_id, user, db)
    key = await db.get(ApiKey, key_id)
    if key is None or key.group_id != group_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key not found")
    if key.revoked_at is None:
        key.revoked_at = now()
        await db.commit()
