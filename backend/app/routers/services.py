"""Services: the public catalogue (landing page) and the ones the caller may use."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.pagination import Page, PaginationDep, paginate
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_access import accessible_service_ids
from app.core.service_stats import service_stats_statement, status_of
from app.core.service_tasks import definitions_of
from app.db import get_db
from app.models.group import Group, UserGroup
from app.models.service import GroupService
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


@router.get(
    "/services/mine",
    summary="Services the caller may use, through the groups they belong to",
    response_model=Page[MyServiceRead],
)
async def list_my_services(
    user: Annotated[RequestContext, Depends(get_current_user)], db: DbSession, page: PaginationDep
) -> Page[MyServiceRead]:
    stmt = (
        service_stats_statement()
        .where(ServiceModel.id.in_(accessible_service_ids(user)))
        .order_by(ServiceModel.name, ServiceModel.id)
    )
    rows, total = await paginate(db, stmt, page)

    # Which of the caller's groups give access to each service of this page.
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
    items = [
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
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)
