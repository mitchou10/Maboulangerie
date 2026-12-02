"""Asking a service to do something, and following it: state, progress, logs.

Open to whoever may use the service (see app.core.service_access): a person (session or personal
key) or a group's service account. Everyone sees their own tasks; a platform admin can open any by
id. The data of a task (input, params, output, logs) is encrypted in the database.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.pagination import Page, PaginationDep, paginate
from app.core.rate_limit import enforce_group_rate_limits
from app.core.registry import now
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_access import can_use_service
from app.core.service_tasks import find_definition
from app.core.task_dispatch import Dispatcher
from app.db import get_db
from app.models.service import Service
from app.models.task import Task, TaskLog, TaskStatus
from app.schemas.tasks import TaskCreate, TaskLogRead, TaskRead, TaskSummary

router = APIRouter(tags=["Tasks"], dependencies=[Depends(enforce_group_rate_limits)])

CurrentUser = Annotated[RequestContext, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


def validate_against(schema: dict | None, value: object, what: str) -> None:
    """422 unless `value` satisfies the JSON Schema the service declared for it (if any)."""
    if schema is None:
        return
    try:
        validator_for(schema)(schema).validate(value)
    except ValidationError as error:
        where = "/".join(str(part) for part in error.absolute_path) or "(root)"
        raise HTTPException(
            status_code=422,
            detail=f"The {what} does not match the service's schema at {where}: {error.message}",
        ) from error


def _owned_by(user: RequestContext):
    if user.group_id:
        return Task.group_id == UUID(user.group_id)
    return Task.owner_email_index == email_index(user.email)


def to_summary(task: Task, service_name: str) -> dict:
    return {
        "id": task.id,
        "service_id": task.service_id,
        "service_name": service_name,
        "task_name": task.task_name,
        "status": task.status,
        "progress": task.progress,
        "progress_message": task.progress_message,
        "error": task.error,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
    }


async def _visible_task(task_id: UUID, user: RequestContext, db: AsyncSession) -> tuple[Task, str]:
    """404 (never 403) for a task that isn't the caller's, so ids reveal nothing."""
    row = (
        await db.execute(
            select(Task, Service.name)
            .join(Service, Service.id == Task.service_id)
            .where(Task.id == task_id)
        )
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    task, name = row
    if not user.is_admin:
        mine = (
            task.group_id == UUID(user.group_id)
            if user.group_id
            else task.owner_email_index == email_index(user.email)
        )
        if not mine:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task, name


@router.post(
    "/services/{service_id}/tasks/{task_name}",
    response_model=TaskRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_task(
    service_id: UUID,
    task_name: str,
    payload: TaskCreate,
    user: CurrentUser,
    db: DbSession,
    dispatcher: Dispatcher,
) -> TaskRead:
    """Runs the task `task_name` of the service (one of those its workers declared), in the
    background: creates it and hands it to the service's queue."""
    service = await db.get(Service, service_id)
    # Same answer for "doesn't exist" and "not yours": ids reveal nothing.
    if service is None or not await can_use_service(db, user, service_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")
    if not service.queue:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This service has no queue yet: no worker has registered for it",
        )
    definition = await find_definition(db, service.id, task_name)
    if definition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"The service '{service.name}' has no task '{task_name}'",
        )
    validate_against(definition.input_schema, payload.input, "input")
    validate_against(definition.params_schema, payload.params, "params")

    task = Task(
        service_id=service.id,
        task_name=definition.name,
        owner_email_index=None if user.group_id else email_index(user.email),
        group_id=UUID(user.group_id) if user.group_id else None,
        input=payload.input,
        params=payload.params,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    try:
        await dispatcher.send(str(task.id), service.queue)
    except Exception as error:
        task.status = TaskStatus.FAILED.value
        task.error = "The task could not be handed to the workers"
        task.finished_at = now()
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The task could not be handed to the workers; it was marked as failed",
        ) from error
    return TaskRead(
        **to_summary(task, service.name), input=task.input, params=task.params, output=None
    )


@router.get("/tasks", response_model=Page[TaskSummary])
async def list_tasks(
    user: CurrentUser,
    db: DbSession,
    page: PaginationDep,
    service_id: Annotated[UUID | None, Query()] = None,
    task_status: Annotated[
        str | None, Query(alias="status", pattern="^(pending|running|succeeded|failed)$")
    ] = None,
) -> Page[TaskSummary]:
    """The caller's own tasks, newest first."""
    stmt = (
        select(Task, Service.name)
        .join(Service, Service.id == Task.service_id)
        .where(_owned_by(user))
        .order_by(Task.created_at.desc(), Task.id)
    )
    if service_id:
        stmt = stmt.where(Task.service_id == service_id)
    if task_status:
        stmt = stmt.where(Task.status == task_status)
    rows, total = await paginate(db, stmt, page)
    return Page(
        items=[TaskSummary(**to_summary(row.Task, row.name)) for row in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/tasks/{task_id}", response_model=TaskRead)
async def get_task(task_id: UUID, user: CurrentUser, db: DbSession) -> TaskRead:
    task, name = await _visible_task(task_id, user, db)
    return TaskRead(
        **to_summary(task, name), input=task.input, params=task.params, output=task.output
    )


@router.get("/tasks/{task_id}/logs", response_model=Page[TaskLogRead])
async def list_task_logs(
    task_id: UUID, user: CurrentUser, db: DbSession, page: PaginationDep
) -> Page[TaskLogRead]:
    """What the worker said while running, oldest first."""
    await _visible_task(task_id, user, db)
    logs, total = await paginate(
        db,
        select(TaskLog).where(TaskLog.task_id == task_id).order_by(TaskLog.id),
        page,
        scalars=True,
    )
    return Page[TaskLogRead](
        items=[
            TaskLogRead(id=log.id, level=log.level, message=log.message, created_at=log.created_at)
            for log in logs
        ],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )
