"""Asking a service to do something, and following it: state, progress, logs.

Open to whoever may use the service (see app.core.service_access): a person (session or personal
key) or a group's service account. Everyone sees their own tasks; a platform admin can open any by
id. The data of a task (input, params, output, logs) is encrypted in the database.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from jsonschema.exceptions import ValidationError
from jsonschema.validators import validator_for
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.pagination import Page, PaginationDep, paginate
from app.core.rate_limit import enforce_group_rate_limits
from app.core.registry import now
from app.core.security.factory import RequestContext, get_current_user
from app.core.service_access import accessible_service_ids, can_use_service
from app.core.service_tasks import find_definition
from app.core.task_dispatch import Dispatcher
from app.core.task_emissions import emission_aggregates, emissions_stats, read_emissions
from app.core.task_timing import (
    capacities,
    duration_seconds,
    estimate_for,
    queue_states,
    queue_view,
)
from app.db import get_db
from app.models.service import Service
from app.models.task import Task, TaskLog, TaskStatus
from app.schemas.tasks import (
    QueueRead,
    ServiceTaskStats,
    TaskCreate,
    TaskDayStats,
    TaskKindStats,
    TaskLogRead,
    TaskQueueInfo,
    TaskRead,
    TaskStats,
    TaskStatusCounts,
    TaskSummary,
)

router = APIRouter(tags=["Tasks"], dependencies=[Depends(enforce_group_rate_limits)])

# More than this many services is not a page of a dashboard.
QUEUES_LIMIT = 200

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
        "energy_kwh": task.energy_kwh,
        "emissions_kg": task.emissions_kg,
        "emissions_estimated": task.emissions_estimated,
        "wait_seconds": duration_seconds(task.created_at, task.started_at),
        "run_seconds": duration_seconds(task.started_at, task.finished_at),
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
        await dispatcher.send(str(task.id), service.queue, service.type)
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
    task_name: Annotated[str | None, Query(description="One task of the service(s)")] = None,
    task_status: Annotated[
        str | None, Query(alias="status", pattern="^(pending|running|succeeded|failed)$")
    ] = None,
    scope: Annotated[str, Query(pattern="^(mine|all)$")] = "mine",
) -> Page[TaskSummary]:
    """The caller's own tasks, newest first. `scope=all` (platform admin) lists everyone's: how a
    service is used, whoever asked. The state is shown, never the data a task carries."""
    if scope == "all" and not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin can see the tasks of everyone",
        )
    stmt = (
        select(Task, Service.name)
        .join(Service, Service.id == Task.service_id)
        .order_by(Task.created_at.desc(), Task.id)
    )
    if scope == "mine":
        stmt = stmt.where(_owned_by(user))
    if service_id:
        stmt = stmt.where(Task.service_id == service_id)
    if task_name:
        stmt = stmt.where(func.lower(Task.task_name) == task_name.lower())
    if task_status:
        stmt = stmt.where(Task.status == task_status)
    rows, total = await paginate(db, stmt, page)
    return Page(
        items=[TaskSummary(**to_summary(row.Task, row.name)) for row in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/tasks/stats", response_model=TaskStats)
async def task_stats(
    user: CurrentUser,
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
    scope: Annotated[str, Query(pattern="^(mine|all)$")] = "mine",
) -> TaskStats:
    """The dashboard: counts by state, success rate, durations, activity per day and per service,
    and the latest failures, over the last `days` days. `scope=all` (platform admin) covers every
    task of the platform; counts reveal nothing of what a task carries."""
    if scope == "all" and not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform admin can see the tasks of everyone",
        )
    today = now().date()
    first_day = today - timedelta(days=days - 1)
    since = datetime.combine(first_day, time.min, tzinfo=UTC)
    conditions = [Task.created_at >= since]
    if scope == "mine":
        conditions.append(_owned_by(user))
    duration = func.extract("epoch", Task.finished_at - Task.started_at)
    finished_ok = (Task.status == TaskStatus.SUCCEEDED.value) & Task.started_at.is_not(None)

    counts = dict(
        (
            await db.execute(
                select(Task.status, func.count()).where(*conditions).group_by(Task.status)
            )
        ).all()
    )
    by_status = TaskStatusCounts(
        **{k: v for k, v in counts.items() if k in TaskStatusCounts.model_fields}
    )
    done = by_status.succeeded + by_status.failed

    average, p95 = (
        await db.execute(
            select(
                func.avg(duration).filter(finished_ok),
                func.percentile_cont(0.95).within_group(duration).filter(finished_ok),
            ).where(*conditions)
        )
    ).one()

    overall_emissions = (await db.execute(select(*emission_aggregates()).where(*conditions))).one()

    per_day: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    day = func.date_trunc("day", func.timezone("UTC", Task.created_at))
    # What was measured, by the day the tasks were asked (sums skip the tasks with no measure).
    measured_per_day = {
        row[0].date(): (row[1] or 0, row[2] or 0)
        for row in (
            await db.execute(
                select(day, func.sum(Task.energy_kwh), func.sum(Task.emissions_kg))
                .where(*conditions)
                .group_by(day)
            )
        ).all()
    }
    for row in (
        await db.execute(
            select(day, Task.status, func.count()).where(*conditions).group_by(day, Task.status)
        )
    ).all():
        per_day[row[0].date()][row[1]] += row[2]
    timeline = []
    for offset in range(days):
        current = first_day + timedelta(days=offset)
        counted = per_day[current]
        timeline.append(
            TaskDayStats(
                day=current,
                total=sum(counted.values()),
                succeeded=counted["succeeded"],
                failed=counted["failed"],
                energy_kwh=measured_per_day.get(current, (0, 0))[0],
                emissions_kg=measured_per_day.get(current, (0, 0))[1],
            )
        )

    p95_sql = func.percentile_cont(0.95).within_group(duration).filter(finished_ok)
    # The wait: from the creation to the real start, for every task that started (whatever its end).
    wait = func.extract("epoch", Task.started_at - Task.created_at)
    started = Task.started_at.is_not(None)
    wait_columns = [
        func.avg(wait).filter(started).label("wait_average"),
        func.percentile_cont(0.95).within_group(wait).filter(started).label("wait_p95"),
        func.max(wait).filter(started).label("wait_max"),
    ]
    succeeded_n = func.count(Task.id).filter(Task.status == "succeeded")
    failed_n = func.count(Task.id).filter(Task.status == "failed")
    services = [
        ServiceTaskStats(
            service_id=row.id,
            service_name=row.name,
            total=row.total,
            succeeded=row.succeeded,
            running=row.running,
            failed=row.failed,
            average_duration_seconds=row.average,
            p95_duration_seconds=row.p95,
            average_wait_seconds=row.wait_average,
            p95_wait_seconds=row.wait_p95,
            max_wait_seconds=row.wait_max,
            emissions=emissions_stats(row),
        )
        for row in (
            await db.execute(
                select(
                    Service.id,
                    Service.name,
                    func.count(Task.id).label("total"),
                    succeeded_n.label("succeeded"),
                    func.count(Task.id).filter(Task.status == "running").label("running"),
                    failed_n.label("failed"),
                    func.avg(duration).filter(finished_ok).label("average"),
                    p95_sql.label("p95"),
                    *wait_columns,
                    *emission_aggregates(),
                )
                .join(Task, Task.service_id == Service.id)
                .where(*conditions)
                .group_by(Service.id, Service.name)
                .order_by(func.count(Task.id).desc(), Service.name)
            )
        ).all()
    ]

    kinds = [
        TaskKindStats(
            service_id=row.id,
            service_name=row.name,
            task_name=row.task_name,
            total=row.total,
            succeeded=row.succeeded,
            failed=row.failed,
            in_progress=row.total - row.succeeded - row.failed,
            error_rate=row.failed / (row.succeeded + row.failed)
            if row.succeeded + row.failed
            else None,
            average_duration_seconds=row.average,
            p95_duration_seconds=row.p95,
            max_duration_seconds=row.longest,
            average_wait_seconds=row.wait_average,
            p95_wait_seconds=row.wait_p95,
            max_wait_seconds=row.wait_max,
            last_used_at=row.last_used,
            emissions=emissions_stats(row),
        )
        for row in (
            await db.execute(
                select(
                    Service.id,
                    Service.name,
                    Task.task_name,
                    func.count(Task.id).label("total"),
                    succeeded_n.label("succeeded"),
                    failed_n.label("failed"),
                    func.avg(duration).filter(finished_ok).label("average"),
                    p95_sql.label("p95"),
                    func.max(duration).filter(finished_ok).label("longest"),
                    func.max(Task.created_at).label("last_used"),
                    *wait_columns,
                    *emission_aggregates(),
                )
                .join(Task, Task.service_id == Service.id)
                .where(*conditions)
                .group_by(Service.id, Service.name, Task.task_name)
                .order_by(func.count(Task.id).desc(), Service.name, Task.task_name)
            )
        ).all()
    ]

    failures = (
        await db.execute(
            select(Task, Service.name)
            .join(Service, Service.id == Task.service_id)
            .where(*conditions, Task.status == "failed")
            .order_by(Task.finished_at.desc(), Task.id)
            .limit(5)
        )
    ).all()

    return TaskStats(
        days=days,
        total=sum(counts.values()),
        by_status=by_status,
        success_rate=by_status.succeeded / done if done else None,
        average_duration_seconds=average,
        p95_duration_seconds=p95,
        emissions=emissions_stats(overall_emissions),
        timeline=timeline,
        services=services,
        tasks=kinds,
        recent_failures=[TaskSummary(**to_summary(row.Task, row.name)) for row in failures],
    )


@router.get("/queues", response_model=list[QueueRead])
async def list_queues(
    user: CurrentUser,
    db: DbSession,
    service_id: Annotated[UUID | None, Query(description="Only this service")] = None,
) -> list[QueueRead]:
    """The line of each service the caller may use, now: how many tasks wait and run, how long the
    oldest has waited, how many workers answer and how many tasks they run at once, and whether
    something looks stuck. A platform admin sees every service. The counts are the service's, not
    only the caller's (a queue is shared); they are states, never what a task carries."""
    stmt = select(Service.id, Service.name).order_by(Service.name, Service.id).limit(QUEUES_LIMIT)
    if service_id:
        stmt = stmt.where(Service.id == service_id)
    if not user.is_admin:
        stmt = stmt.where(Service.id.in_(accessible_service_ids(user)))
    services = (await db.execute(stmt)).all()
    ids = [row.id for row in services]
    states = await queue_states(db, ids)
    live = await capacities(db, ids)
    return [
        QueueRead(
            service_id=row.id,
            service_name=row.name,
            pending=states[row.id].pending,
            running=states[row.id].running,
            oldest_pending_age_seconds=states[row.id].oldest_pending_age_seconds,
            workers=live[row.id].workers,
            concurrency=live[row.id].slots,
            stalled=states[row.id].stalled,
            stalled_running=states[row.id].stalled_running,
        )
        for row in services
    ]


@router.get("/tasks/{task_id}", response_model=TaskRead)
async def get_task(task_id: UUID, user: CurrentUser, db: DbSession) -> TaskRead:
    task, name = await _visible_task(task_id, user, db)
    queue = None
    if task.status in (TaskStatus.PENDING.value, TaskStatus.RUNNING.value):
        estimate = await estimate_for(db, task)
        view = await queue_view(db, task) if task.status == TaskStatus.PENDING.value else None
        queue = TaskQueueInfo(
            queue_position=view.position if view else None,
            queue_length=view.length if view else None,
            eta_low_seconds=estimate.low_seconds,
            eta_high_seconds=estimate.high_seconds,
            longer_than_usual=estimate.longer_than_usual,
        )
    return TaskRead(
        **to_summary(task, name),
        input=task.input,
        params=task.params,
        output=task.output,
        emissions=read_emissions(task),
        worker_instance=task.worker_instance,
        queue=queue,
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
