"""Tasks: one request to a service, with its state, its progress and its logs.

What a task carries is the data of the people who use the services (what they send, what comes
back, what the worker says about it): all of it is encrypted at rest - input, params, output, the
progress message, the error, and every log line. The state (status, progress, dates) stays readable
so the tasks can be listed and filtered.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.encrypted import EncryptedJSON, EncryptedString


class TaskStatus(enum.StrEnum):
    PENDING = "pending"  # created, waiting for a worker to take it
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


FINISHED = (TaskStatus.SUCCEEDED, TaskStatus.FAILED)


class LogLevel(enum.StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class Task(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_owner_created", "owner_email_index", "created_at"),)

    service_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Which of the service's tasks this is (its name, as declared by the workers).
    task_name: Mapped[str] = mapped_column(String, nullable=False)
    # Who asked: a person (their email fingerprint) or, for a group's service account, the group.
    owner_email_index: Mapped[str | None] = mapped_column(String, nullable=True)
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("groups.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=TaskStatus.PENDING.value, index=True
    )
    # 0-100, reported by the worker; 100 once it succeeded.
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    progress_message: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)
    input: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    params: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    output: Mapped[object | None] = mapped_column(EncryptedJSON, nullable=True)
    error: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The worker that ran it (its instance id, as registered). A plain string, not a foreign key:
    # instances are forgotten once they stop, and the task keeps where it ran.
    worker_instance: Mapped[str | None] = mapped_column(String, nullable=True)
    # What the worker measured of the task (CodeCarbon), null while there is no measure: a task
    # without one is not a task that consumed nothing. Readable, not encrypted, like the dates: it
    # says nothing of what the task carries, and the dashboard adds it up in SQL.
    energy_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    emissions_kg: Mapped[float | None] = mapped_column(Float, nullable=True)  # kg of CO2 equivalent
    cpu_energy_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    ram_energy_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    gpu_energy_kwh: Mapped[float | None] = mapped_column(Float, nullable=True)
    cpu_utilisation_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    ram_peak_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    # True when the energy was estimated (the TDP of the processor), not read from a counter.
    emissions_estimated: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # The rest of the measure (powers, duration, country, version of the tracker).
    emissions_details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


class TaskLog(Base):
    __tablename__ = "task_logs"

    # A sequence, not a uuid: log lines are read back in the order they were written.
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)

    task_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    message: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
