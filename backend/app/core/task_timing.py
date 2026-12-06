"""How long tasks wait and run, where a task is in the line, and how long it has left.

All of it is computed from the tasks table (the source of truth, whatever the broker is), and says
nothing of what a task carries: only states and dates. It is an estimate, not a promise:

- a worker may take several messages ahead (Celery prefetches) and run several tasks at once, and
  tasks that were retried or have a priority do not follow the order of creation: "the n-th" is
  approximately the n-th;
- how long a task takes often depends on the size of its input (pages, minutes of audio, length of a
  text), which is unknown here. The typical duration of a *type* of task (the median and the p95 of
  the last ones that succeeded) is an order of magnitude, so the answer is a range, and it is null
  when there is too little history to say anything.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import alive_cutoff, now
from app.models.service import ServiceInstance
from app.models.task import Task, TaskStatus

# The history of a type of task: its last successful runs, and how many are needed to say anything.
HISTORY_SIZE = 100
MIN_HISTORY = 5
# A task still waiting after this long, with no worker alive, is probably stuck.
STALLED_PENDING_SECONDS = 15 * 60
# A task that runs for more than this many times its p95 probably lost its worker.
STALLED_RUNNING_FACTOR = 3


@dataclass(frozen=True)
class Typical:
    """What a type of task usually takes to run, in seconds."""

    median: float
    p95: float
    samples: int


def duration_seconds(start: datetime | None, end: datetime | None) -> float | None:
    """`end - start` in seconds; null while either date is missing (not started, not finished)."""
    if start is None or end is None:
        return None
    return max(0.0, (end - start).total_seconds())


async def typical_durations(db: AsyncSession, service_id: UUID) -> dict[str, Typical]:
    """The typical run time of each type of task of a service, from its last `HISTORY_SIZE`
    successful runs. A type with fewer than `MIN_HISTORY` runs is left out: no figure is better
    than an invented one."""
    run = func.extract("epoch", Task.finished_at - Task.started_at)
    recent = (
        select(
            Task.task_name.label("name"),
            run.label("run"),
            func.row_number()
            .over(partition_by=Task.task_name, order_by=Task.finished_at.desc())
            .label("rank"),
        )
        .where(
            Task.service_id == service_id,
            Task.status == TaskStatus.SUCCEEDED.value,
            Task.started_at.is_not(None),
            Task.finished_at.is_not(None),
        )
        .subquery()
    )
    rows = await db.execute(
        select(
            recent.c.name,
            func.count(),
            func.percentile_cont(0.5).within_group(recent.c.run),
            func.percentile_cont(0.95).within_group(recent.c.run),
        )
        .where(recent.c.rank <= HISTORY_SIZE)
        .group_by(recent.c.name)
        .having(func.count() >= MIN_HISTORY)
    )
    return {name: Typical(median, p95, n) for name, n, median, p95 in rows.all()}


@dataclass(frozen=True)
class Capacity:
    """What the live workers of a service can take at once."""

    workers: int
    # Tasks they run at the same time: the `concurrency` each reported (1 when it did not).
    slots: int


def capacity_of(instances: list[ServiceInstance]) -> Capacity:
    slots = 0
    for instance in instances:
        value = (instance.info or {}).get("concurrency")
        slots += (
            value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 1
        )
    return Capacity(workers=len(instances), slots=slots)


async def capacities(db: AsyncSession, service_ids: list[UUID]) -> dict[UUID, Capacity]:
    """The live capacity of each service (an instance is alive while its heartbeat is recent)."""
    if not service_ids:
        return {}
    instances = (
        await db.scalars(
            select(ServiceInstance).where(
                ServiceInstance.service_id.in_(service_ids),
                ServiceInstance.last_heartbeat_at >= alive_cutoff(),
            )
        )
    ).all()
    grouped: dict[UUID, list[ServiceInstance]] = {sid: [] for sid in service_ids}
    for instance in instances:
        grouped[instance.service_id].append(instance)
    return {sid: capacity_of(found) for sid, found in grouped.items()}


@dataclass(frozen=True)
class Remaining:
    """The time a running task has left, as a range; both null when it can't be said."""

    low: float | None
    high: float | None
    # Running for longer than the p95 of its type: not an estimate, a warning.
    longer_than_usual: bool = False


def remaining_of_running(task: Task, typical: Typical | None, at: datetime) -> Remaining:
    """From the progress the worker reports when it is usable, else from the typical duration."""
    elapsed = duration_seconds(task.started_at, at) or 0.0
    by_progress = None
    if 0 < task.progress < 100 and elapsed > 0:
        by_progress = elapsed * (100 - task.progress) / task.progress
    if typical is not None and elapsed > typical.p95:
        # Longer than 95 % of its kind: the usual figures say nothing about the end of this one.
        if by_progress is None:
            return Remaining(None, None, longer_than_usual=True)
        return Remaining(by_progress, by_progress, longer_than_usual=True)
    if by_progress is not None:
        high = max(by_progress, typical.p95 - elapsed) if typical else by_progress
        return Remaining(by_progress, high)
    if typical is None:
        return Remaining(None, None)
    return Remaining(max(0.0, typical.median - elapsed), max(0.0, typical.p95 - elapsed))


@dataclass(frozen=True)
class QueueView:
    """Where a pending task is in the line of its service."""

    position: int
    length: int


async def queue_view(db: AsyncSession, task: Task) -> QueueView:
    """The place of a pending task among the pending ones of its service: 1 + those created before
    it (ties broken by id, so no two tasks share a place)."""
    ahead = Task.created_at < task.created_at
    same_instant_before = (Task.created_at == task.created_at) & (Task.id < task.id)
    in_line = (Task.service_id == task.service_id) & (Task.status == TaskStatus.PENDING.value)
    row = (
        await db.execute(
            select(
                func.count().filter(ahead | same_instant_before),
                func.count(),
            ).where(in_line)
        )
    ).one()
    return QueueView(position=row[0] + 1, length=row[1])


@dataclass(frozen=True)
class Estimate:
    low_seconds: float | None = None
    high_seconds: float | None = None
    longer_than_usual: bool = False


async def estimate_for(db: AsyncSession, task: Task) -> Estimate:
    """The time left for a pending or running task, as a range (the medians against the p95): null
    when the history of its type is too short, when no worker is alive to take it, or when it is
    already longer than the p95 of its kind."""
    at = now()
    typical = await typical_durations(db, task.service_id)
    own = typical.get(task.task_name)

    if task.status == TaskStatus.RUNNING.value:
        remaining = remaining_of_running(task, own, at)
        return Estimate(remaining.low, remaining.high, remaining.longer_than_usual)
    if task.status != TaskStatus.PENDING.value or own is None:
        return Estimate()

    capacity = (await capacities(db, [task.service_id]))[task.service_id]
    if capacity.slots == 0:
        return Estimate()  # nobody is there to take it: it will not move

    # What the workers still have to do before this task starts: what is running, then the tasks
    # in front of it, each by the typical duration of its own type.
    low = high = 0.0
    for running in await db.scalars(
        select(Task).where(
            Task.service_id == task.service_id, Task.status == TaskStatus.RUNNING.value
        )
    ):
        remaining = remaining_of_running(running, typical.get(running.task_name), at)
        if remaining.low is None or remaining.high is None:
            return Estimate()
        low += remaining.low
        high += remaining.high
    before = Counter(
        dict(
            (
                await db.execute(
                    select(Task.task_name, func.count())
                    .where(
                        Task.service_id == task.service_id,
                        Task.status == TaskStatus.PENDING.value,
                        (Task.created_at < task.created_at)
                        | ((Task.created_at == task.created_at) & (Task.id < task.id)),
                    )
                    .group_by(Task.task_name)
                )
            ).all()
        )
    )
    for name, count in before.items():
        kind = typical.get(name)
        if kind is None:
            return Estimate()
        low += count * kind.median
        high += count * kind.p95
    return Estimate(low / capacity.slots + own.median, high / capacity.slots + own.p95)


@dataclass(frozen=True)
class QueueState:
    pending: int
    running: int
    oldest_pending_age_seconds: float | None
    stalled: bool
    stalled_running: int


async def queue_states(db: AsyncSession, service_ids: list[UUID]) -> dict[UUID, QueueState]:
    """The state of the line of each service now: what waits, what runs, how long the oldest has
    waited, and whether something looks stuck (see `STALLED_PENDING_SECONDS` and
    `STALLED_RUNNING_FACTOR`). It only tells: nothing is changed."""
    if not service_ids:
        return {}
    at = now()
    counted = {
        row[0]: row
        for row in (
            await db.execute(
                select(
                    Task.service_id,
                    func.count().filter(Task.status == TaskStatus.PENDING.value),
                    func.count().filter(Task.status == TaskStatus.RUNNING.value),
                    func.min(Task.created_at).filter(Task.status == TaskStatus.PENDING.value),
                )
                .where(
                    Task.service_id.in_(service_ids),
                    Task.status.in_([TaskStatus.PENDING.value, TaskStatus.RUNNING.value]),
                )
                .group_by(Task.service_id)
            )
        ).all()
    }
    live = await capacities(db, service_ids)
    states = {}
    for service_id in service_ids:
        _, pending, running, oldest = counted.get(service_id, (service_id, 0, 0, None))
        age = duration_seconds(oldest, at)
        stuck_running = 0
        if running:
            typical = await typical_durations(db, service_id)
            for task in await db.scalars(
                select(Task).where(
                    Task.service_id == service_id, Task.status == TaskStatus.RUNNING.value
                )
            ):
                kind = typical.get(task.task_name)
                elapsed = duration_seconds(task.started_at, at)
                if kind and elapsed and elapsed > STALLED_RUNNING_FACTOR * kind.p95:
                    stuck_running += 1
        stalled = (
            pending > 0
            and live[service_id].workers == 0
            and age is not None
            and age > STALLED_PENDING_SECONDS
        ) or stuck_running > 0
        states[service_id] = QueueState(pending, running, age, stalled, stuck_running)
    return states
