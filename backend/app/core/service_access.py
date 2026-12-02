"""Who may use a service: the members of a group it is linked to (and platform admins)."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.security.factory import RequestContext
from app.models.group import UserGroup
from app.models.service import GroupService


def accessible_service_ids(user: RequestContext):
    """A subquery of the ids of the services the caller reaches: through the groups they belong
    to, or, for a group's service account, through that group alone."""
    if user.group_id:
        return select(GroupService.service_id).where(GroupService.group_id == UUID(user.group_id))
    return (
        select(GroupService.service_id)
        .join(UserGroup, UserGroup.group_id == GroupService.group_id)
        .where(UserGroup.email_index == email_index(user.email))
    )


async def can_use_service(db: AsyncSession, user: RequestContext, service_id: UUID) -> bool:
    """The check a service-facing endpoint makes before doing work for `user`."""
    if user.is_admin:
        return True
    found = await db.scalar(
        accessible_service_ids(user).where(GroupService.service_id == service_id)
    )
    return found is not None
