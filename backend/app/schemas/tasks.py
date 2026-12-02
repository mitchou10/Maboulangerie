from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

TaskStatus = Literal["pending", "running", "succeeded", "failed"]
LogLevel = Literal["debug", "info", "warning", "error"]


class TaskCreate(BaseModel):
    # Validated against the service's input_schema / params_schema when it declared them.
    input: dict = Field(default_factory=dict)
    params: dict = Field(default_factory=dict)


class TaskSummary(BaseModel):
    """What a list shows: the state, not the data."""

    id: UUID
    service_id: UUID
    service_name: str
    # Which of the service's tasks it is.
    task_name: str
    status: TaskStatus
    progress: int
    progress_message: str | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class TaskRead(TaskSummary):
    input: dict | None
    params: dict | None
    output: Any | None


class TaskLogRead(BaseModel):
    id: int
    level: LogLevel
    message: str
    created_at: datetime


# --- what a worker sends (through the SDK) -----------------------------------------------------


class TaskStart(BaseModel):
    """What the worker needs to do the job: only given to a worker of the task's service."""

    id: UUID
    # Which task to run: the worker picks the handler of that name.
    name: str
    input: dict
    params: dict


class TaskProgress(BaseModel):
    progress: int = Field(ge=0, le=100)
    message: str = Field(default="", max_length=1000)


class TaskLogEntry(BaseModel):
    level: LogLevel = "info"
    message: str = Field(min_length=1, max_length=10_000)


class TaskLogBatch(BaseModel):
    entries: list[TaskLogEntry] = Field(min_length=1, max_length=200)


class TaskComplete(BaseModel):
    # Anything JSON; checked against the service's output_schema when it declared one.
    output: Any = None


class TaskFail(BaseModel):
    error: str = Field(min_length=1, max_length=10_000)


# --- the dashboard -----------------------------------------------------------------------------


class TaskStatusCounts(BaseModel):
    pending: int = 0
    running: int = 0
    succeeded: int = 0
    failed: int = 0


class TaskDayStats(BaseModel):
    """What was asked on one day (UTC), and how it ended so far."""

    day: date
    total: int
    succeeded: int
    failed: int


class ServiceTaskStats(BaseModel):
    service_id: UUID
    service_name: str
    total: int
    succeeded: int
    running: int
    failed: int
    average_duration_seconds: float | None
    p95_duration_seconds: float | None


class TaskKindStats(BaseModel):
    """How one task of one service was used: how often, how long it takes, how often it fails."""

    service_id: UUID
    service_name: str
    task_name: str
    # Uses over the period (every task asked, whatever its state).
    total: int
    succeeded: int
    failed: int
    in_progress: int
    # failed / (succeeded + failed): null while none of its tasks has finished.
    error_rate: float | None
    # Of the succeeded ones that have both dates.
    average_duration_seconds: float | None
    p95_duration_seconds: float | None
    max_duration_seconds: float | None
    last_used_at: datetime


class TaskStats(BaseModel):
    days: int
    # Over the period.
    total: int
    by_status: TaskStatusCounts
    # succeeded / (succeeded + failed): null while nothing has finished.
    success_rate: float | None
    # Of the succeeded tasks that have both dates.
    average_duration_seconds: float | None
    p95_duration_seconds: float | None
    # One entry per day of the period, the oldest first, empty days included.
    timeline: list[TaskDayStats]
    services: list[ServiceTaskStats]
    tasks: list[TaskKindStats]
    recent_failures: list[TaskSummary]
