"""Application groups and their members.

Only a Keycloak admin manages groups and memberships - enforced at the API layer once it exists,
not here.
"""

import uuid

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.encrypted import EncryptedString


class Group(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "groups"

    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")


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
