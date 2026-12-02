"""Managing the registry: the services, their instances, and the keys workers register with.

A service normally appears by itself when a worker registers (see app.routers.registry); creating
one here is for the API only. Platform admin only (Keycloak ``admin``/``realm-admin``).
"""

from datetime import timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.pagination import Page, PaginationDep, paginate
from app.core.registry import alive_cutoff, forget_cutoff, generate_api_key, now
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_queue import ensure_queue_is_free
from app.core.service_stats import service_stats_statement, silent_of, status_of
from app.core.service_tasks import SCHEMA_FIELDS, definitions_of, find_definition
from app.db import get_db
from app.models.group import Group
from app.models.service import GroupService, Service, ServiceInstance, ServiceTask, WorkerKey
from app.schemas.groups import GroupRead
from app.schemas.services import (
    InstanceRead,
    ServiceCreate,
    ServiceRead,
    ServiceUpdate,
    TaskDefinitionRead,
    TaskDefinitionUpdate,
    WorkerKeyCreate,
    WorkerKeyCreated,
    WorkerKeyRead,
)


async def require_platform_admin(
    user: Annotated[RequestContext, Depends(get_current_user)],
) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin can manage services",
        )


router = APIRouter(
    prefix="/admin/services",
    tags=["Services (admin)"],
    dependencies=[Depends(require_platform_admin)],
)

DbSession = Annotated[AsyncSession, Depends(get_db)]


def _to_read(row, tasks: list[TaskDefinitionRead]) -> ServiceRead:
    service: Service = row.Service
    return ServiceRead(
        id=service.id,
        name=service.name,
        description=service.description,
        queue=service.queue,
        type=service.type,
        tasks=tasks,
        alive_instances=row.alive,
        silent_instances=silent_of(row),
        status=status_of(row),
        registered_at=service.registered_at,
        last_seen_at=row.last_seen,
        created_at=service.created_at,
    )


async def _read_one(service_id: UUID, db: AsyncSession) -> ServiceRead:
    row = (await db.execute(service_stats_statement().where(Service.id == service_id))).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return _to_read(row, (await definitions_of(db, [service_id]))[service_id])


async def _get_or_404(service_id: UUID, db: AsyncSession) -> Service:
    service = await db.get(Service, service_id)
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    return service


@router.post("", response_model=ServiceRead, status_code=status.HTTP_201_CREATED)
async def create_service(payload: ServiceCreate, db: DbSession) -> ServiceRead:
    queue = payload.queue.strip() if payload.queue else None
    if queue:
        await ensure_queue_is_free(db, queue)
    service = Service(
        name=payload.name.strip(),
        description=payload.description,
        queue=queue,
        type=payload.type,
    )
    db.add(service)
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A service with this name or queue already exists",
        ) from error
    return await _read_one(service.id, db)


@router.get("", response_model=Page[ServiceRead])
async def list_services(db: DbSession, page: PaginationDep) -> Page[ServiceRead]:
    rows, total = await paginate(
        db, service_stats_statement().order_by(Service.name, Service.id), page
    )
    tasks = await definitions_of(db, [row.Service.id for row in rows])
    return Page(
        items=[_to_read(row, tasks[row.Service.id]) for row in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/{service_id}", response_model=ServiceRead)
async def get_service(service_id: UUID, db: DbSession) -> ServiceRead:
    return await _read_one(service_id, db)


@router.patch("/{service_id}", response_model=ServiceRead)
async def update_service(service_id: UUID, payload: ServiceUpdate, db: DbSession) -> ServiceRead:
    service = await _get_or_404(service_id, db)
    if payload.description is not None:
        service.description = payload.description
    await db.commit()
    return await _read_one(service_id, db)


async def _definition_or_404(service_id: UUID, name: str, db: AsyncSession) -> ServiceTask:
    await _get_or_404(service_id, db)
    task = await find_definition(db, service_id, name)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@router.patch("/{service_id}/tasks/{name}", response_model=TaskDefinitionRead)
async def update_task_definition(
    service_id: UUID, name: str, payload: TaskDefinitionUpdate, db: DbSession
) -> ServiceTask:
    """Changes a task's contract. A schema sent as null is removed, which lets a worker declare a
    new one; a field left out is kept."""
    task = await _definition_or_404(service_id, name, db)
    sent = payload.model_fields_set
    if payload.description is not None:
        task.description = payload.description
    for field in SCHEMA_FIELDS:
        if field in sent:
            setattr(task, field, getattr(payload, field))
    await db.commit()
    await db.refresh(task)
    return task


@router.delete("/{service_id}/tasks/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task_definition(service_id: UUID, name: str, db: DbSession) -> None:
    """Forgets a task kind (the tasks already run keep their history)."""
    await db.delete(await _definition_or_404(service_id, name, db))
    await db.commit()


@router.delete("/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_service(service_id: UUID, db: DbSession) -> None:
    service = await _get_or_404(service_id, db)
    await db.delete(service)
    await db.commit()


@router.get("/{service_id}/instances", response_model=Page[InstanceRead])
async def list_instances(
    service_id: UUID, db: DbSession, page: PaginationDep
) -> Page[InstanceRead]:
    await _get_or_404(service_id, db)
    instances, total = await paginate(
        db,
        select(ServiceInstance)
        .where(
            ServiceInstance.service_id == service_id,
            ServiceInstance.last_heartbeat_at >= forget_cutoff(),
        )
        .order_by(ServiceInstance.last_heartbeat_at.desc(), ServiceInstance.id),
        page,
        scalars=True,
    )
    cutoff = alive_cutoff()
    return Page(
        items=[
            InstanceRead(
                instance_id=i.instance_id,
                version=i.version,
                info=i.info,
                started_at=i.started_at,
                last_heartbeat_at=i.last_heartbeat_at,
                alive=i.last_heartbeat_at >= cutoff,
            )
            for i in instances
        ],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/{service_id}/groups", response_model=Page[GroupRead])
async def list_service_groups(
    service_id: UUID, db: DbSession, page: PaginationDep
) -> Page[GroupRead]:
    """The groups whose members may use this service (linked from the group's own page)."""
    await _get_or_404(service_id, db)
    groups, total = await paginate(
        db,
        select(Group)
        .join(GroupService, GroupService.group_id == Group.id)
        .where(GroupService.service_id == service_id)
        .order_by(Group.name, Group.id),
        page,
        scalars=True,
    )
    return Page[GroupRead](items=groups, total=total, limit=page.limit, offset=page.offset)


keys_router = APIRouter(
    prefix="/admin/worker-keys",
    tags=["Worker keys (admin)"],
    dependencies=[Depends(require_platform_admin)],
)


@keys_router.post("", response_model=WorkerKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_key(payload: WorkerKeyCreate, db: DbSession) -> WorkerKeyCreated:
    """The full key is in this answer only: it can't be retrieved afterwards."""
    key, prefix, key_hash = generate_api_key()
    record = WorkerKey(
        label=payload.label,
        service_name=(payload.service_name or "").strip() or None,
        expires_at=(
            None
            if payload.expires_in_seconds is None
            else now() + timedelta(seconds=payload.expires_in_seconds)
        ),
        prefix=prefix,
        key_hash=key_hash,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return WorkerKeyCreated(**WorkerKeyRead.model_validate(record).model_dump(), key=key)


@keys_router.get("", response_model=Page[WorkerKeyRead])
async def list_keys(db: DbSession, page: PaginationDep) -> Page[WorkerKeyRead]:
    keys, total = await paginate(
        db,
        select(WorkerKey).order_by(WorkerKey.created_at.desc(), WorkerKey.id),
        page,
        scalars=True,
    )
    return Page[WorkerKeyRead](items=keys, total=total, limit=page.limit, offset=page.offset)


@keys_router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_key(key_id: UUID, db: DbSession) -> None:
    key = await db.get(WorkerKey, key_id)
    if key is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key not found")
    if key.revoked_at is None:
        key.revoked_at = now()
        await db.commit()
