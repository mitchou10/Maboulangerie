"""Who may use a service: the members of a group it is linked to (and platform admins)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.security.factory import RequestContext
from app.models.group import UserGroup
from app.models.service import GroupService


def accessible_service_ids(email: str):
    """A subquery of the ids of the services this person reaches through their groups."""
    return (
        select(GroupService.service_id)
        .join(UserGroup, UserGroup.group_id == GroupService.group_id)
        .where(UserGroup.email_index == email_index(email))
    )


async def can_use_service(db: AsyncSession, user: RequestContext, service_id: UUID) -> bool:
    """The check a service-facing endpoint makes before doing work for `user`."""
    if user.is_admin:
        return True
    found = await db.scalar(
        accessible_service_ids(user.email).where(GroupService.service_id == service_id)
    )
    return found is not None
