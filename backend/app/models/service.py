"""Services (reusable technical workers such as OCR) and the instances that serve them.

  * ``services``          - what is registered. A service appears when a worker first registers
    for it (or when an admin creates it through the API); nobody sets how many instances it has.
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

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class Service(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "services"

    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # When a worker first registered for this service; NULL = nothing ever has ("pending"). Kept on
    # the service because instances come and go.
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# Two services don't differ only by case.
Index("ux_services_lower_name", func.lower(Service.name), unique=True)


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
