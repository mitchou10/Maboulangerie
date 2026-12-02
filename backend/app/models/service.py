"""Services (reusable technical workers such as OCR) and the instances that serve them.

  * ``services``          - what is registered. A service appears when a worker first registers
    for it (or when an admin creates it through the API); nobody sets how many instances it has.
  * ``service_tasks``     - the kinds of task the service runs, each with its JSON Schema contract.
  * ``worker_keys``       - what a worker presents to register: not tied to one service, but may be
    limited to one by name. Only a hash is stored.
  * ``service_instances`` - the running copies. The backend gives each its id when it registers,
    then it reports a heartbeat. An instance is alive while its last heartbeat is recent (see
    app.core.registry); nothing marks it dead explicitly.
  * ``group_services``    - which groups may use which services: everyone who is a member of a
    group may use the services linked to it (see app.core.service_access).

How many instances a service has is whatever registered: the backend records, it never creates
instances.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.encrypted import EncryptedString


class Service(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "services"

    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # When a worker first registered for this service; NULL = nothing ever has ("pending"). Kept on
    # the service because instances come and go.
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The queue this service's workers consume. One queue belongs to one service: two services
    # can't share it (their workers would take each other's tasks). NULL until one is declared.
    queue: Mapped[str | None] = mapped_column(String, nullable=True)
    # How tasks reach its workers: "celery" (a Celery worker) or "simple" (a plain consumer of a
    # broker queue, RabbitMQ for now). Fixed by the first worker that registers.
    type: Mapped[str] = mapped_column(
        String, nullable=False, default="celery", server_default="celery"
    )


# Two services don't differ only by case, nor do two queues.
Index("ux_services_lower_name", func.lower(Service.name), unique=True)
Index("ux_services_lower_queue", func.lower(Service.queue), unique=True)


class ServiceTask(UUIDMixin, TimestampMixin, Base):
    """A kind of task a service can run, declared by its workers: a name to point at it, and its
    contract as JSON Schema documents (NULL = not declared)."""

    __tablename__ = "service_tasks"

    service_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    input_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    params_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    output_schema: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


# A service has one task of a given name, whatever the case.
Index("ux_service_tasks_name", ServiceTask.service_id, func.lower(ServiceTask.name), unique=True)


class WorkerKey(UUIDMixin, TimestampMixin, Base):
    """A credential for registering workers. The key itself is shown once, at creation: only its
    SHA-256 is kept (the key is random and long, so a fast hash is enough), plus a short prefix to
    recognise it in a list."""

    __tablename__ = "worker_keys"

    label: Mapped[str] = mapped_column(String, nullable=False, default="", server_default="")
    # When set, the key only works for the service of this name (case-insensitive); NULL = any.
    service_name: Mapped[str | None] = mapped_column(String, nullable=True)
    prefix: Mapped[str] = mapped_column(String, nullable=False)
    key_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    # After this, the key can no longer register new instances; instances it already enrolled keep
    # their heartbeat (only revoking cuts everything). NULL = never expires.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ServiceInstance(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "service_instances"

    service_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Given by the backend when the instance registers; unique, so a heartbeat needs no service.
    instance_id: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    version: Mapped[str] = mapped_column(String, nullable=False, default="", server_default="")
    # Free-form facts the worker reports about itself (queues, concurrency...).
    info: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )


class GroupService(UUIDMixin, TimestampMixin, Base):
    """Access: the members of `group_id` may use `service_id`. Managed by a platform admin."""

    __tablename__ = "group_services"
    __table_args__ = (UniqueConstraint("group_id", "service_id", name="ux_group_services"),)

    group_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class ApiKey(UUIDMixin, TimestampMixin, Base):
    """A key to call the API without a browser session, belonging either to one person (a personal
    key, acting as them) or to a group (its service account: it reaches the group's services and
    draws on the group's rate limit). Like worker keys, only a hash is kept."""

    __tablename__ = "api_keys"
    __table_args__ = (
        # Exactly one owner: a group, or a person.
        CheckConstraint(
            "(group_id IS NULL) <> (owner_email_index IS NULL)", name="ck_api_keys_one_owner"
        ),
    )

    label: Mapped[str] = mapped_column(String, nullable=False, default="", server_default="")
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("groups.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    owner_email: Mapped[str | None] = mapped_column(EncryptedString, nullable=True)
    owner_email_index: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
    prefix: Mapped[str] = mapped_column(String, nullable=False)
    key_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
