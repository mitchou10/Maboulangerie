"""Per-group and per-member rate limiting, on top of the official Redis SDK (`redis_fastapi`).

The SDK's ``rate_limit()`` dependency applies one fixed limit per route, so it cannot express "this
group gets 60/min, this member of it 10/min" - those values live in the database and change at
runtime. We use its imperative ``RateLimitBackend.hit`` instead, which takes the limit per call.

A request counts against, for each group the caller belongs to:
  1. the member's own counter, if their admin set a personal limit;
  2. the group's shared counter, if a platform admin set a group limit.
The personal counter is checked first, so a member already over their own limit doesn't also burn
the group's budget. Whichever is exceeded first answers 429; the group's limit always wins in the
end, since every member draws from the same counter.
"""

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from redis_fastapi import RateLimitBackendDep
from sqlalchemy import literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.security.factory import RequestContext, get_current_user
from app.db import get_db
from app.models.group import Group, UserGroup

WINDOW_SECONDS = 60


async def enforce_group_rate_limits(
    user: Annotated[RequestContext, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limiter: RateLimitBackendDep,
) -> None:
    if user.group_id:
        # A group's service account has no membership: it only draws on the group's budget.
        stmt = select(
            literal(None).label("member_id"),
            literal(None).label("member_limit"),
            Group.id.label("group_id"),
            Group.rate_limit.label("group_limit"),
        ).where(Group.id == UUID(user.group_id))
    else:
        stmt = (
            select(
                UserGroup.id.label("member_id"),
                UserGroup.rate_limit.label("member_limit"),
                Group.id.label("group_id"),
                Group.rate_limit.label("group_limit"),
            )
            .join(Group, Group.id == UserGroup.group_id)
            .where(UserGroup.email_index == email_index(user.email))
        )
    for membership in (await db.execute(stmt)).all():
        checks = (
            (f"member:{membership.member_id}", membership.member_limit, "Member rate limit hit"),
            (f"group:{membership.group_id}", membership.group_limit, "Group rate limit hit"),
        )
        for identifier, limit, detail in checks:
            if limit is None:
                continue
            result = await limiter.hit(
                identifier, limit=limit, window=WINDOW_SECONDS, scope="quota"
            )
            if not result.allowed:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(max(1, int(result.retry_after)))},
                )
