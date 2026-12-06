"""What a worker does about a task it was handed (through the SDK): take it, report, finish.

Authenticated by a worker key, limited to the service of the task. Only the task's id travels on
the queue; the data comes from here, so it never goes through the broker.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import now
from app.core.service_auth import CallingKey, key_allows
from app.core.service_tasks import find_definition
from app.core.task_emissions import apply_emissions
from app.db import get_db
from app.models.service import Service, ServiceInstance
from app.models.task import FINISHED, Task, TaskLog, TaskStatus
from app.routers.tasks import validate_against
from app.schemas.tasks import (
    TaskComplete,
    TaskFail,
    TaskLogBatch,
    TaskProgress,
    TaskStart,
    TaskTake,
)

router = APIRouter(prefix="/registry/tasks", tags=["Registry (workers)"])

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def _own_task(task_id: UUID, key: CallingKey, db: AsyncSession) -> tuple[Task, Service]:
    """404 for a task that doesn't exist or isn't for a service this key may act on."""
    row = (
        await db.execute(
            select(Task, Service)
            .join(Service, Service.id == Task.service_id)
            .where(Task.id == task_id)
        )
    ).first()
    if row is None or not key_allows(key, row.Service.name):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown task")
    return row.Task, row.Service


def _require_open(task: Task) -> None:
    if task.status in FINISHED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The task is finished")


@router.post("/{task_id}/start", response_model=TaskStart)
async def start(
    task_id: UUID, key: CallingKey, db: DbSession, payload: TaskTake | None = None
) -> TaskStart:
    """The worker takes the task: it becomes `running` and the worker gets its data. Asking again
    while it runs (a retry of the same message) gives the data again. The body is optional: the
    worker may tell its instance id, kept on the task (only if it is an instance of the service)."""
    task, _ = await _own_task(task_id, key, db)
    _require_open(task)
    if task.status == TaskStatus.PENDING:
        task.status = TaskStatus.RUNNING.value
        task.started_at = now()
        if payload and payload.instance_id:
            known = await db.scalar(
                select(ServiceInstance.id).where(
                    ServiceInstance.instance_id == payload.instance_id,
                    ServiceInstance.service_id == task.service_id,
                )
            )
            if known is not None:
                task.worker_instance = payload.instance_id
        await db.commit()
    return TaskStart(
        id=task.id, name=task.task_name, input=task.input or {}, params=task.params or {}
    )


@router.post("/{task_id}/progress", status_code=status.HTTP_204_NO_CONTENT)
async def progress(
    task_id: UUID, payload: TaskProgress, key: CallingKey, db: DbSession
) -> Response:
    task, _ = await _own_task(task_id, key, db)
    _require_open(task)
    task.progress = payload.progress
    task.progress_message = payload.message or None
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/logs", status_code=status.HTTP_204_NO_CONTENT)
async def add_logs(
    task_id: UUID, payload: TaskLogBatch, key: CallingKey, db: DbSession
) -> Response:
    task, _ = await _own_task(task_id, key, db)
    # Logs may still arrive just after the end (a worker flushing its last lines): accepted.
    db.add_all(
        TaskLog(task_id=task.id, level=entry.level, message=entry.message)
        for entry in payload.entries
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/complete", status_code=status.HTTP_204_NO_CONTENT)
async def complete(
    task_id: UUID, payload: TaskComplete, key: CallingKey, db: DbSession
) -> Response:
    """The output must satisfy the service's output_schema if it has one; otherwise the task fails
    (and the worker is told, 422) rather than hand its caller something off-contract."""
    task, service = await _own_task(task_id, key, db)
    _require_open(task)
    # Before anything can fail the task: it consumed what it did, whatever its output is worth.
    apply_emissions(task, payload.emissions)
    definition = await find_definition(db, service.id, task.task_name)
    try:
        validate_against(definition.output_schema if definition else None, payload.output, "output")
    except HTTPException as error:
        task.status = TaskStatus.FAILED.value
        task.error = str(error.detail)
        task.finished_at = now()
        await db.commit()
        raise
    task.status = TaskStatus.SUCCEEDED.value
    task.output = payload.output
    task.progress = 100
    task.finished_at = now()
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/fail", status_code=status.HTTP_204_NO_CONTENT)
async def fail(task_id: UUID, payload: TaskFail, key: CallingKey, db: DbSession) -> Response:
    task, _ = await _own_task(task_id, key, db)
    _require_open(task)
    apply_emissions(task, payload.emissions)
    task.status = TaskStatus.FAILED.value
    task.error = payload.error
    task.finished_at = now()
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
