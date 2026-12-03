"""Services: the public catalogue (landing page) and the ones the caller may use."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.pagination import Page, PaginationDep, paginate
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_access import accessible_service_ids
from app.core.service_stats import service_stats_statement, status_of
from app.core.service_tasks import definitions_of
from app.db import get_db
from app.models.group import Group, UserGroup
from app.models.service import GroupService, ServiceTask
from app.models.service import Service as ServiceModel
from app.schemas.services import MyServiceRead, Service

router = APIRouter(tags=["Services"])

# A short public list (one entry per registered service); capped rather than paginated.
CATALOGUE_LIMIT = 100

DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("/services", summary="List available services (public)", response_model=list[Service])
async def list_services(db: DbSession) -> list[Service]:
    result = await db.execute(
        select(ServiceModel.name, ServiceModel.description)
        .order_by(ServiceModel.name, ServiceModel.id)
        .limit(CATALOGUE_LIMIT)
    )
    return [Service(name=row.name, description=row.description) for row in result.all()]


def _like(text: str) -> str:
    """The text as a LIKE pattern for 'contains it', with its own % and _ taken literally."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _matching(text: str):
    """Services whose name or description, or the name or description of one of their tasks,
    contains `text` (any case)."""
    pattern = _like(text.strip())
    in_a_task = select(ServiceTask.service_id).where(
        or_(
            ServiceTask.name.ilike(pattern, escape="\\"),
            ServiceTask.description.ilike(pattern, escape="\\"),
        )
    )
    return or_(
        ServiceModel.name.ilike(pattern, escape="\\"),
        ServiceModel.description.ilike(pattern, escape="\\"),
        ServiceModel.id.in_(in_a_task),
    )


async def _read_my_services(db: AsyncSession, user: RequestContext, rows) -> list[MyServiceRead]:
    """The rows of `service_stats_statement` as what the caller sees of them: status, tasks, and
    which of their groups give them access."""
    # Which of the caller's groups give access to each service.
    group_names: dict = {row.Service.id: [] for row in rows}
    if rows:
        links_stmt = (
            select(GroupService.service_id, Group.name)
            .join(Group, Group.id == GroupService.group_id)
            .where(GroupService.service_id.in_(group_names))
            .order_by(Group.name)
        )
        if user.group_id:
            links_stmt = links_stmt.where(Group.id == UUID(user.group_id))
        else:
            links_stmt = links_stmt.join(UserGroup, UserGroup.group_id == Group.id).where(
                UserGroup.email_index == email_index(user.email)
            )
        links = await db.execute(links_stmt)
        for service_id, name in links.all():
            group_names[service_id].append(name)

    tasks = await definitions_of(db, [row.Service.id for row in rows])
    return [
        MyServiceRead(
            id=row.Service.id,
            name=row.Service.name,
            description=row.Service.description,
            type=row.Service.type,
            status=status_of(row),
            tasks=tasks[row.Service.id],
            groups=group_names[row.Service.id],
        )
        for row in rows
    ]


@router.get(
    "/services/mine",
    summary="Services the caller may use, through the groups they belong to",
    response_model=Page[MyServiceRead],
)
async def list_my_services(
    user: Annotated[RequestContext, Depends(get_current_user)],
    db: DbSession,
    page: PaginationDep,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Only the services whose name or description, or that of one of their "
            "tasks, contains this text",
        ),
    ] = None,
) -> Page[MyServiceRead]:
    stmt = (
        service_stats_statement()
        .where(ServiceModel.id.in_(accessible_service_ids(user)))
        .order_by(ServiceModel.name, ServiceModel.id)
    )
    if q:
        stmt = stmt.where(_matching(q))
    rows, total = await paginate(db, stmt, page)
    items = await _read_my_services(db, user, rows)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get(
    "/services/mine/{service_id}",
    summary="One of the services the caller may use, with the contract of its tasks",
    response_model=MyServiceRead,
)
async def get_my_service(
    service_id: UUID, user: Annotated[RequestContext, Depends(get_current_user)], db: DbSession
) -> MyServiceRead:
    stmt = service_stats_statement().where(
        ServiceModel.id == service_id, ServiceModel.id.in_(accessible_service_ids(user))
    )
    rows = (await db.execute(stmt)).all()
    if not rows:
        # Same answer for "doesn't exist" and "not yours": ids reveal nothing.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return (await _read_my_services(db, user, rows))[0]
