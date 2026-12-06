from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

TaskStatus = Literal["pending", "running", "succeeded", "failed"]
LogLevel = Literal["debug", "info", "warning", "error"]


class TaskCreate(BaseModel):
    # Validated against the service's input_schema / params_schema when it declared them.
    input: dict = Field(default_factory=dict)
    params: dict = Field(default_factory=dict)


# A measure is a finite number that is not negative.
Measure = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class TaskEmissions(BaseModel):
    """What a worker measured of a task (with CodeCarbon, through the SDK). Only the energy and the
    CO2 are required: the rest is what the worker could tell, and unknown fields are ignored."""

    model_config = ConfigDict(extra="ignore")

    energy_kwh: Measure
    emissions_kg: Measure  # kg of CO2 equivalent
    duration_seconds: Measure | None = None  # as measured by the tracker
    cpu_energy_kwh: Measure | None = None
    ram_energy_kwh: Measure | None = None
    gpu_energy_kwh: Measure | None = None
    cpu_power_watts: Measure | None = None  # average over the task
    ram_power_watts: Measure | None = None
    gpu_power_watts: Measure | None = None
    cpu_utilisation_percent: Measure | None = None  # average; above 100 with several cores
    ram_peak_bytes: int | None = Field(default=None, ge=0)
    # True when the energy is an estimate (the TDP of the processor), not read from a counter.
    estimated: bool | None = None
    # The country whose electricity mix gave the CO2.
    country_iso_code: str | None = Field(default=None, max_length=8)
    codecarbon_version: str | None = Field(default=None, max_length=40)


class TaskEmissionsRead(BaseModel):
    """The measure of a task as it was kept: null for what the worker did not tell."""

    energy_kwh: float
    emissions_kg: float
    duration_seconds: float | None = None
    cpu_energy_kwh: float | None = None
    ram_energy_kwh: float | None = None
    gpu_energy_kwh: float | None = None
    cpu_power_watts: float | None = None
    ram_power_watts: float | None = None
    gpu_power_watts: float | None = None
    cpu_utilisation_percent: float | None = None
    ram_peak_bytes: int | None = None
    estimated: bool | None = None
    country_iso_code: str | None = None
    codecarbon_version: str | None = None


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
    # What the worker measured, null when it did not (not zero: it is not a measure).
    energy_kwh: float | None = None
    emissions_kg: float | None = None
    emissions_estimated: bool | None = None
    # Computed when read: from the creation (the task is handed to the queue right after) to the
    # real start (the worker called `start`), and from the start to the end. Null until then.
    wait_seconds: float | None = None
    run_seconds: float | None = None


class TaskQueueInfo(BaseModel):
    """Where a task that is not finished stands. Approximate: see app.core.task_timing."""

    # For a pending task: its place among the pending tasks of its service (1 = next) and how many
    # there are. Null once it started.
    queue_position: int | None = None
    queue_length: int | None = None
    # The time left, as a range (typical durations of its type: medians, then p95). Null when the
    # history of this type is too short or no worker is alive.
    eta_low_seconds: float | None = None
    eta_high_seconds: float | None = None
    # Running for longer than the p95 of its type: no estimate, but worth a look.
    longer_than_usual: bool = False


class TaskRead(TaskSummary):
    input: dict | None
    params: dict | None
    output: Any | None
    # The whole measure (CPU, RAM, GPU...), and the worker that ran the task.
    emissions: TaskEmissionsRead | None = None
    worker_instance: str | None = None
    # Only for a task that is pending or running.
    queue: TaskQueueInfo | None = None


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


class TaskTake(BaseModel):
    """What a worker may tell when it takes a task (the body is optional)."""

    # Its instance id, as registered: kept on the task, to know where it ran.
    instance_id: str | None = Field(default=None, max_length=200)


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
    # See TaskEmissions. Not typed on purpose: a measure that is off is ignored, it must never
    # keep the task from being completed.
    emissions: Any = None


class TaskFail(BaseModel):
    error: str = Field(min_length=1, max_length=10_000)
    # A task that fails consumed energy too. See TaskComplete.
    emissions: Any = None


# --- the dashboard -----------------------------------------------------------------------------


class TaskStatusCounts(BaseModel):
    pending: int = 0
    running: int = 0
    succeeded: int = 0
    failed: int = 0


class EmissionsStats(BaseModel):
    """The energy and the CO2 of the tasks that were measured. A task with no measure is not
    counted as zero: it is left out, and `measured` tells how many were counted."""

    measured: int = 0
    # Of the measured ones, how many had an estimated energy rather than a read one.
    estimated: int = 0
    energy_kwh: float = 0
    emissions_kg: float = 0
    cpu_energy_kwh: float = 0
    ram_energy_kwh: float = 0
    gpu_energy_kwh: float = 0
    # Per measured task: null while none was measured.
    average_energy_kwh: float | None = None
    average_emissions_kg: float | None = None
    average_cpu_utilisation_percent: float | None = None
    p95_ram_peak_bytes: float | None = None
    max_ram_peak_bytes: int | None = None


class TaskDayStats(BaseModel):
    """What was asked on one day (UTC), and how it ended so far."""

    day: date
    total: int
    succeeded: int
    failed: int
    # Of the tasks asked that day that were measured (0 when none).
    energy_kwh: float = 0
    emissions_kg: float = 0


class ServiceTaskStats(BaseModel):
    service_id: UUID
    service_name: str
    total: int
    succeeded: int
    running: int
    failed: int
    average_duration_seconds: float | None
    p95_duration_seconds: float | None
    # How long its tasks waited before a worker really started them (all that started).
    average_wait_seconds: float | None = None
    p95_wait_seconds: float | None = None
    max_wait_seconds: float | None = None
    emissions: EmissionsStats = Field(default_factory=EmissionsStats)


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
    average_wait_seconds: float | None = None
    p95_wait_seconds: float | None = None
    max_wait_seconds: float | None = None
    last_used_at: datetime
    emissions: EmissionsStats = Field(default_factory=EmissionsStats)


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
    emissions: EmissionsStats = Field(default_factory=EmissionsStats)
    # One entry per day of the period, the oldest first, empty days included.
    timeline: list[TaskDayStats]
    services: list[ServiceTaskStats]
    tasks: list[TaskKindStats]
    recent_failures: list[TaskSummary]


class QueueRead(BaseModel):
    """The line of one service, now. Counts of states only: nothing of what the tasks carry, and
    the totals of the service whoever asked."""

    service_id: UUID
    service_name: str
    pending: int
    running: int
    # How long the oldest pending task has waited.
    oldest_pending_age_seconds: float | None
    # Instances that answer (recent heartbeat), and the tasks they run at once (`concurrency`).
    workers: int
    concurrency: int
    # Looks stuck: tasks wait with no worker alive for a long time, or some run for far longer
    # than the p95 of their type. Only told, never acted on.
    stalled: bool
    stalled_running: int
