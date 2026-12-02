"""Application groups and their members.

Only a Keycloak admin can create a group. Adding a member is open to the platform admin too, but
also to any existing member of that group with role=admin (enforced in app.routers.groups, not
here).

Rate limits (requests per minute, ``None`` = unlimited): a group has one shared by all its members
(only a platform admin sets it); each membership has its own, set by the group's admin. A member
is therefore capped by their own limit *and* by the group's - see app.core.rate_limit.
"""

import enum
import uuid

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.encrypted import EncryptedString


class GroupRole(enum.StrEnum):
    """A member's permissions within one specific group (not a platform-wide role)."""

    ADMIN = "admin"
    MEMBER = "member"


class Group(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "groups"

    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    # Requests per minute shared by every member of the group. NULL = no group-wide limit.
    rate_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)


# Two groups don't differ only by case.
Index("ux_groups_lower_name", func.lower(Group.name), unique=True)


class UserGroup(UUIDMixin, TimestampMixin, Base):
    """A person's membership in a group.

    The person is identified by their email - encrypted at rest - since there is no local user
    table yet (identity lives in Keycloak).
    """

    __tablename__ = "user_groups"
    __table_args__ = (UniqueConstraint("group_id", "email_index", name="ux_user_groups_email"),)

    group_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(EncryptedString, nullable=False)
    # Fingerprint of `email` (`app.core.crypto.email_index`): finds a membership without
    # decrypting every row.
    email_index: Mapped[str] = mapped_column(String, nullable=False, index=True)
    role: Mapped[GroupRole] = mapped_column(
        SAEnum(
            GroupRole,
            native_enum=False,
            length=20,
            values_callable=lambda roles: [r.value for r in roles],
        ),
        nullable=False,
        default=GroupRole.MEMBER,
        server_default=GroupRole.MEMBER.value,
    )
    # Requests per minute for this member alone, set by the group's admin. NULL = no personal limit
    # (the group's own limit still applies).
    rate_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
